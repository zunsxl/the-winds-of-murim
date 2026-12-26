"""Can a carrier with a load walk onto every timber flight, and off it again?

  python -m tools.shuangjin.arch.landmarks.stairways [--staged] [names]

check_stairs measures the treads and what hangs over them. This looks at the floor in front of the first riser and behind the last one. It
draws the render triangles in plan between shin and load height, keeps only boards, paving and treads at that level as ground, and finds the
widest route from the stair to a place the stair must serve. Furnishing is not included. Built in memory unless --staged is given.
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_closing, distance_transform_edt, label

from tools.shuangjin.arch.landmarks import doorways
from tools.shuangjin.arch.landmarks.check_stairs import TIMBER

CELL = .025
SHIN, LOAD = .24, 2.4       # a person steps over anything lower, and the load is 2.4 m tall
CARRIER = 1.2               # narrowest route for someone with a load on the shoulder
# The half-landing of the signal tower hangs 2 m over the terrace inside a frame braced at 2.25 m. Its keeper climbs with a jar of oil, not
# with freight, so there the route is judged for one person under a 1.9 m load.
KEEPER = {"tower": (1.9, .9)}
LEVEL = .13                 # ground within this of the storey level, thresholds included

LOT = {"BlackMarketDen": ("den", "D1-01"), "CanalWarehouse": ("warehouse", "D2-01"), "CustomsHouse": ("customs", "D3-01"),
       "PortGuildhall": ("guildhall", "D3-02"), "GrandTeahouse": ("teahouse", "D4-01"), "SignalTower": ("tower", "D6-02")}
# Stair width, then what the foot and the head must reach, in the order of TIMBER. A flight that turns reaches the next one's landing.
ROUTES = (
    (1.5, [(12.5, -9.5)], [(3.4, -7.0)]),
    (2.0, [(0, -4.8)], [(0, -5.0), (0, 5.0)]),
    (2.0, [(0, -3.4), (-11, -3)], [(-12.65, 6.1)]),
    (2.0, [(-12.65, 6.1)], [(-4, 6.1), (-9, 0)]),
    (2.0, [(3, 2.6)], [(13.65, 7.5)]),
    (2.0, [(11.42, 7.5)], [(3, 4.5), (7.5, 2.4)]),
    (2.0, [(-1, -9)], [(10.7, -11.0)]),
    (2.0, [(8.5, -11.0)], [(0, -5.2)]),
    (2.0, [(-6.2, 0)], [(-3, -4), (4.2, -5)]),
    (1.8, [(1.5, 0)], [(-2.5, -2.2)]),
    (1.55, [(-2.5, -2.4), (0, 0)], [(-2.5, 2.5)]),
    (1.55, [(-2.5, 2.5)], [(3, 0)]),
)



def draw(tri, lo, hi, window, cell=CELL):
    """Plan mask of the triangles clipped to lo < z < hi. Walls seen edge on still mark the cells they cross."""
    x0, y0, x1, y1 = window
    k = ((tri[..., 2].max(1) > lo) & (tri[..., 2].min(1) < hi) & (tri[..., 0].max(1) > x0) & (tri[..., 0].min(1) < x1)
         & (tri[..., 1].max(1) > y0) & (tri[..., 1].min(1) < y1))
    image = Image.new("1", (int(round((x1 - x0) / cell)), int(round((y1 - y0) / cell))))
    pen = ImageDraw.Draw(image)
    for t in tri[k]:
        poly = list(t)
        for sg, edge in ((1, lo), (-1, hi)):
            cut = []
            for a, b in zip(poly, poly[1:] + poly[:1]):
                p, q = sg * (a[2] - edge), sg * (b[2] - edge)
                if p >= 0:
                    cut.append(a)
                if p * q < 0:
                    cut.append(a + (b - a) * p / (p - q))
            poly = cut
        if len(poly) > 1:
            pen.polygon([((p[0] - x0) / cell, (p[1] - y0) / cell) for p in poly], fill=1, outline=1)
    return np.asarray(image)


def width(tri, level, start, goal, ground=True, load=LOAD):
    """Widest clear route in metres from the start rectangle (x0, y0, x1, y1) to the goal point on the floor at this level, and the
    place that limits it. Cells that an edge merely crosses count as full, so a true width reads up to two cells short."""
    pts = np.array([start[:2], start[2:], goal])
    window = (*(pts.min(0) - 5), *(pts.max(0) + 5))       # wide enough for a detour, since its edge counts as a wall
    free = ~draw(tri, level + SHIN, level + load, window)
    if ground:      # joints between boards and slabs are no holes
        flat = np.ptp(tri[..., 2], axis=1) < .02
        up = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])[:, 2] > 0
        floor = np.pad(draw(tri[flat & up], level - LEVEL, level + LEVEL, window), 8)
        free &= binary_closing(floor, iterations=4)[8:-8, 8:-8]
    room = distance_transform_edt(np.pad(free, 1))[1:-1, 1:-1] * CELL * 2 - CELL
    cell = lambda p: tuple(np.clip(np.round((np.asarray(p) - window[:2]) / CELL).astype(int), 0, np.array(room.shape[::-1]) - 1)[::-1])
    a, b = cell(np.minimum(start[:2], start[2:])), cell(np.maximum(start[:2], start[2:]))
    foot = np.zeros_like(free)
    foot[a[0]:b[0] + 1, a[1]:b[1] + 1] = True
    good, bad = 0.0, min(float(room[foot].max()), float(room[cell(goal)])) + CELL
    while bad - good > CELL / 2:
        w = (good + bad) / 2
        lab, _ = label(room >= w)
        if lab[cell(goal)] and (lab[foot] == lab[cell(goal)]).any():
            good = w
        else:
            bad = w
    if not good:
        return 0.0, start[:2]
    lab, _ = label(room >= good + 2 * CELL)
    away = [distance_transform_edt(~np.isin(lab, np.unique(lab[k & (lab > 0)]))) if (lab[k] > 0).any() else distance_transform_edt(~k)
            for k in (foot, near(room.shape, cell(goal), .8))]
    way = np.where(label(room >= good - 1e-9)[0] > 0, away[0] + away[1], np.inf)
    i, j = np.unravel_index(np.argmin(way + 5 * np.abs(room - good)), way.shape)
    return good, (round(float(window[0] + j * CELL), 2), round(float(window[1] + i * CELL), 2))


def near(shape, at, radius):
    y, x = np.ogrid[:shape[0], :shape[1]]
    return (x - at[1]) ** 2 + (y - at[0]) ** 2 <= (radius / CELL) ** 2


def clear_width(tri, flight):
    """Narrowest free width over the treads of one flight, from knee to head height, between walls, posts, newels and rails."""
    _, x, y, yaw, bottom, top, count, going = flight
    q = np.radians(yaw)
    local = (tri - (x, y, bottom)) @ np.array([[np.cos(q), -np.sin(q), 0], [np.sin(q), np.cos(q), 0], [0, 0, 1]])
    out = []
    for i in range(1, count):
        z = (top - bottom) * i / count
        p = doorways.clip(local, (-2, (i - 1) * going + .02, z + .4), (2, i * going - .02, z + 1.9))[:, 0]
        out.append(min(p[p > 0], default=2) - max(p[p < 0], default=-2))
    return float(min(out))


def ends(flight, wide):
    """Rectangles a person first stands in, beyond the lowest and the highest riser. As deep as a carrier is wide."""
    _, x, y, yaw, _, _, count, going = flight
    q = np.radians(yaw)
    along, across = np.array([-np.sin(q), np.cos(q)]), np.array([np.cos(q), np.sin(q)])
    out = []
    for d in ((-CARRIER, -.02), ((count - 1) * going + .05, (count - 1) * going + CARRIER)):
        c = np.array([[x, y] + along * a + across * s for a in d for s in (-(wide / 2 - .1), wide / 2 - .1)])
        out.append((*c.min(0), *c.max(0)))
    return out


def lane(tri, level, start, yaw, load=LOAD):
    """Widest strip, in metres, that stays free over the whole depth of a start rectangle. width() starts from any free spot in it, so it
    cannot tell that something stands between that spot and the first tread."""
    x0, y0, x1, y1 = start
    full = draw(tri, level + SHIN, level + load, (x0 - 1, y0 - 1, x1 + 1, y1 + 1))
    a, b = int(round(1 / CELL)), [int(round((d + 1) / CELL)) for d in (y1 - y0, x1 - x0)]
    taken = full[a:b[0], a:b[1]].any(axis=0 if yaw % 180 == 0 else 1)
    best = run = 0
    for cell in taken:
        run = 0 if cell else run + 1
        best = max(best, run)
    return best * CELL


def survey(place, name):
    """Widest route at the foot and head of every flight in one landmark."""
    tri = np.concatenate(list(place["parts"].values()))
    load, least = KEEPER.get(name, (LOAD, CARRIER))
    out = []
    for flight, (wide, foot, head) in zip(TIMBER, ROUTES, strict=True):
        if LOT[flight[0].split("_")[0]][0] == name:
            lower, upper = ends(flight, wide)
            reach = lambda level, start, goals, ground=True: min(width(tri, level, start, g, ground, load) for g in goals)
            # the den's stair stands on the quay, which is not part of its mesh
            (a, p), (b, q) = reach(flight[4], lower, foot, name != "den"), reach(flight[5], upper, head)
            out.append({"flight": flight[:4], "foot": a, "head": b, "at": (p, q), "clear": clear_width(tri, flight),
                        "ok": bool(min(a, b) >= least - 2 * CELL)})
    return out


def measured(name):
    return survey(doorways.built(name), name)


def main(args):
    names = [a for a in args if not a.startswith("--")] or [n for n, _ in LOT.values()]
    if "--staged" in args:
        ids = dict(LOT.values())
        found = [survey(doorways.staged(ids[n]), n) for n in names]
    else:
        with ProcessPoolExecutor(4) as ex:
            found = list(ex.map(measured, names))
    bad = 0
    for name, rows in zip(names, found):
        for r in rows:
            bad += not r["ok"]
            print(f"{name} {r['flight'][0]} at {r['flight'][1:3]}: foot {r['foot']:.2f} m near {r['at'][0]}, "
                  f"head {r['head']:.2f} m near {r['at'][1]}, flight {r['clear']:.2f} m clear{'' if r['ok'] else ' FAULT'}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
