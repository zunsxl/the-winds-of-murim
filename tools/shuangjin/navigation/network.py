"""Thin millions of measured supports into a route network without jumping between storeys."""
from __future__ import annotations

import numpy as np
from scipy.sparse import csgraph
from scipy.spatial import cKDTree

from .ground import STEP
from .passages import trace


def anchors(ground, places, passages):
    """Keep every destination. Fill broad spaces between them so a walker can join off the centre line."""
    required = set(places.values())
    for a, b in passages:
        required.update((a, b))
    fixed = np.array(sorted(required), dtype=np.int32)
    if not ground.reached[fixed].all():
        raise ValueError("An isolated passage cannot join the footpaths")
    sites = np.flatnonzero(ground.reached & (ground.clearance >= 3)).astype(np.int32)
    _, nearest = cKDTree(ground.xyz[fixed]).query(ground.xyz[sites], distance_upper_bound=270, workers=4)
    sites = sites[nearest == len(fixed)]
    # A 4 m square at each level contributes the clearest sample near its middle.
    tile = np.array([400, 400, 300])
    keys = (ground.xyz[sites] // tile).astype(np.int32)
    code = (keys[:, 2] * 512 + keys[:, 1]) * 512 + keys[:, 0]
    score = np.linalg.norm(ground.xyz[sites, :2] % 400 - 200, axis=1) - 18 * ground.clearance[sites]
    order = np.lexsort((score, code))
    chosen = sites[order][np.r_[True, np.diff(code[order]) != 0]]
    return np.sort(np.r_[fixed, chosen])


def boundaries(graph, dist, owner):
    """Where two nearest-destination regions touch, keep their cheapest connection."""
    starts, ends, costs = [], [], []
    for first in range(0, len(owner), 250000):
        last = min(len(owner), first + 250000)
        span = slice(graph.indptr[first], graph.indptr[last])
        a = np.repeat(np.arange(first, last, dtype=np.int32), np.diff(graph.indptr[first:last + 1]))
        b = graph.indices[span]
        meet = (owner[a] >= 0) & (owner[a] < owner[b])
        starts.append(a[meet])
        ends.append(b[meet])
        costs.append(graph.data[span][meet])
    a, b = np.concatenate(starts), np.concatenate(ends)
    total = dist[a] + dist[b] + np.concatenate(costs)
    key = owner[a].astype(np.int64) * len(owner) + owner[b]
    order = np.lexsort((total, key))
    best = order[np.r_[True, np.diff(key[order]) != 0]]
    return zip(a[best], b[best])


def chains(ground, graph, places, passages):
    starts = anchors(ground, places, passages)
    distance, prev, owner = csgraph.dijkstra(graph, indices=starts, min_only=True, return_predecessors=True)
    print(f"{len(starts)} routing points before fitting turns", flush=True)

    def back(i):
        result = []
        while i >= 0:
            result.append(int(i))
            i = prev[i]
        return result

    for a, b in boundaries(graph, distance, owner):
        if (owner[a], owner[b]) not in passages and (owner[b], owner[a]) not in passages:
            yield back(a)[::-1] + back(b)


def visible(ground, a, b):
    cells = trace(ground, a, b)
    if (cells < 0).any() or not ground.reached[cells].all():
        return False
    if (abs(np.diff(ground.xyz[cells, 2])) > STEP).any():
        return False
    # Avoid grazing a wall while cutting a corner. In the narrowest stretch the extra margin vanishes.
    margin = min(1, ground.clearance[a], ground.clearance[b])
    return ground.clearance[cells].min() >= margin


def simplify(ground, path):
    """Stretch over a straight, supported run. Split bends at the greatest deviation."""
    # Keep either end within joining range after a stop, even down a long fenced alley.
    if len(path) > 2 and np.linalg.norm(ground.xyz[path[0]] - ground.xyz[path[-1]]) > 800:
        middle = len(path) // 2
        yield from simplify(ground, path[:middle + 1])
        yield from simplify(ground, path[middle:])
        return
    if len(path) <= 2 or visible(ground, path[0], path[-1]):
        yield path
        return
    points = ground.xyz[path]
    direction = points[-1] - points[0]
    rel = points - points[0]
    normal = rel - (rel @ direction / (direction @ direction))[:, None] * direction
    worst = np.linalg.norm(normal, axis=1)
    middle = int(worst.argmax()) if worst.max() > 1 else len(path) // 2
    yield from simplify(ground, path[:middle + 1])
    yield from simplify(ground, path[middle:])


def fit(ground, graph, places, passages):
    # Keep each segment's measured chain until the editor has checked the full, continuous sweep.
    runs = {}
    for path in chains(ground, graph, places, passages):
        for segment in simplify(ground, path):
            a, b = segment[0], segment[-1]
            runs[min(a, b), max(a, b)] = segment
    return list(runs.values())
