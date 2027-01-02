"""Bake Shuangjin's surveyed routes into Content/Data/Footpaths.

    python -B -m tools.shuangjin.navigation.survey
    python -B -m tools.shuangjin.navigation.bake

Run both after a change to the map or its collision. The editor batch in the second command
checks every straight run in both directions, subdividing any corner that clips a solid.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict

from tools.shuangjin.common.frame import ROOT, load_city
from .check_runs import check
from .dressing import clearance_boxes, exclude_dressing
from .ground import Ground
from .network import fit
from .passages import cart_way, prepare
from .places import destinations

DATA = ROOT / "Content/Data/Footpaths"


def component(walks, places):
    """Keep only swept runs connected to the city. Never drop a required destination."""
    adjacent = defaultdict(set)
    for a, b in walks:
        adjacent[a].add(b)
        adjacent[b].add(a)
    pending = [next(iter(places.values()))]
    reached = set(pending)
    while pending:
        for other in adjacent[pending.pop()]:
            if other not in reached:
                reached.add(other)
                pending.append(other)
    isolated = [name for name, row in places.items() if row not in reached]
    if isolated:
        raise ValueError(f"Places cut off after collision checks: {isolated}")
    # Partial runs that end at an obstruction do not lead anywhere. Remove the dead ends,
    # preserving every named stop and both approaches to every guarded link.
    required = set(places.values())
    pending = [k for k in reached - required if len(adjacent[k]) == 1]
    while pending:
        unused = pending.pop()
        reached.remove(unused)
        other = adjacent[unused].pop()
        adjacent[other].remove(unused)
        if other not in required and len(adjacent[other]) == 1:
            pending.append(other)
    return reached


def rounded(row):
    return [int(v) if float(v).is_integer() else float(v) for v in row.round(2)]


def records(ground, places, actions, checked):
    walks = {tuple(sorted(pair)) for pair in checked["passed"]}
    gates = {tuple(sorted(pair)): name for pair, name in actions.items()}
    for pair, name in gates.items():
        if pair not in walks:
            raise ValueError(f"Blocked opening or crossing: {name or pair}")
    reached = component(walks, places)
    ordered = sorted(reached, key=lambda k: tuple(ground.xyz[k]))
    index = {k: i for i, k in enumerate(ordered)}
    points = [rounded(ground.xyz[k]) for k in ordered]
    links = []
    for a, b in walks:
        if a in reached and b in reached:
            link = sorted((index[a], index[b]))
            name = gates.get((a, b))
            if name:
                link.append("cart" if name.startswith("ST-") else name)
            links.append(link)
    return dict(points=points, links=sorted(links), places=sorted([name, index[k]] for name, k in places.items()))


def encoded(value):
    return json.dumps(value, separators=(",", ":"), allow_nan=False).encode("ascii")


def files(data, city):
    """Bound each file for the runtime reader, including its envelope and final newline."""
    output = {}
    hashes = []

    def fresh():
        return dict(schemaVersion=1, page=len(hashes), points=[], links=[], places=[], obstacles=[])

    def finish():
        binary = encoded(page) + b"\n"
        if len(binary) > 65536:
            raise ValueError("Page too large")
        hashes.append(hashlib.sha256(binary).hexdigest())
        output[f"{page['page']:03}.json"] = binary

    page = fresh()
    size = len(encoded(page)) + 1
    for key, rows in data.items():
        for row in rows:
            n = len(encoded(row)) + 1
            if size + n > 65536:
                finish()
                page = fresh()
                size = len(encoded(page)) + 1
            page[key].append(row)
            size += n
    finish()
    manifest = dict(schemaVersion=1, pointCount=len(data["points"]), linkCount=len(data["links"]),
                    placeCount=len(data["places"]), obstacleCount=len(data["obstacles"]),
                    cartWay=[rounded(p) for p in cart_way(city)], pages=hashes)
    output["Index.json"] = encoded(manifest) + b"\n"
    return output


def build():
    city = load_city()
    ground = Ground()
    boxes = list(clearance_boxes(city))
    exclude_dressing(ground, boxes)
    actions = prepare(ground, city)
    graph, _ = ground.connect(actions)
    places = destinations(ground, city, actions)
    paths = fit(ground, graph, places, actions)
    del graph
    checked = check(ground, paths, actions)
    data = records(ground, places, actions, checked)
    data["obstacles"] = [rounded(box) for box in boxes]
    print(f"{len(data['places'])} places, {len(data['points'])} points, {len(data['links'])} swept links")
    return files(data, city)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare the bake to the shipped pages without writing")
    args = parser.parse_args()
    output = build()
    old = {f.name for f in DATA.glob("[0-9][0-9][0-9].json")}
    if args.check:
        if old - output.keys() or any((DATA / name).read_bytes() != content for name, content in output.items()):
            raise SystemExit("Footpaths differ from the saved city")
        return
    DATA.mkdir(parents=True, exist_ok=True)
    for name, content in output.items():
        (DATA / name).write_bytes(content)
    for name in old - output.keys():
        (DATA / name).unlink()


if __name__ == "__main__":
    main()
