"""Pure-stdlib Catmull-Rom 4-tuple spline sampling shared across terrain, DCC, and UE import tools."""

from __future__ import annotations

from typing import List, Sequence, Tuple


def catmull_rom_samples(
    waypoints: Sequence[Sequence[float]],
    samples_per_seg: int = 18,
) -> List[Tuple[float, float, float, float]]:
    """Evaluate a 4-component (x, y, z, half_width) Catmull-Rom spline along waypoints."""
    pts = [tuple(float(v) for v in w) for w in waypoints]
    n = len(pts)
    out: List[Tuple[float, float, float, float]] = []
    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        count = samples_per_seg + (1 if i == n - 2 else 0)
        for s in range(count):
            t = s / float(samples_per_seg)
            t2 = t * t
            t3 = t2 * t
            vals = []
            for k in range(4):
                v = 0.5 * (
                    2.0 * p1[k]
                    + (-p0[k] + p2[k]) * t
                    + (2.0 * p0[k] - 5.0 * p1[k] + 4.0 * p2[k] - p3[k]) * t2
                    + (-p0[k] + 3.0 * p1[k] - 3.0 * p2[k] + p3[k]) * t3
                )
                vals.append(v)
            out.append((vals[0], vals[1], vals[2], vals[3]))
    return out
