"""The shoreline exactly as Study 02 draws it. Nothing here invents a coast inside the drawn sheet."""
from __future__ import annotations

import re

import numpy as np

from tools.shuangjin.common.frame import PLAN_HTML, load_plan
from tools.shuangjin.survey.geom import area, flatten_path, seg_hits

SHEET = (-36.0, -32.0, 484.0, 598.0)


def _path(name: str) -> str:
    text = PLAN_HTML.read_text(encoding="utf-8")
    match = re.search(rf'<path id="{name}" d="([^"]+)"', text)
    if match is None:
        raise RuntimeError(f"The plan drawing has no {name} outline")
    return match.group(1)


def shores(step: float = 1.5) -> dict[str, np.ndarray]:
    """mainland and island land polygons plus the tidal inlet cut into the mainland."""
    return {"mainland": flatten_path(_path("coast"), step), "island": flatten_path(_path("island"), step),
            "inlet": np.array(load_plan()["pool"], float)}


def form_lines(step: float = 4.0) -> list[np.ndarray]:
    """The four hillside form lines of the mainland, west to east."""
    text = PLAN_HTML.read_text(encoding="utf-8")
    block = re.search(r'<g fill="none" stroke="#707f6d"[^>]*>(.*?)</g>', text, re.S).group(1)
    return [flatten_path(d, step) for d in re.findall(r'<path d="([^"]+)"', block)]


def water_cut(a, b, land: dict[str, np.ndarray]) -> tuple[float, tuple, tuple]:
    """Length of open water on segment ab and the two shoreline crossings."""
    ts = []
    for name in ("mainland", "island"):
        p = land[name]
        for q0, q1 in zip(p, np.roll(p, -1, axis=0)):
            hit = seg_hits(a, b, q0, q1)
            if hit:
                ts.append(hit[0])
    ts = sorted(ts)
    mid = [(ts[i], ts[i + 1]) for i in range(len(ts) - 1)]
    best = max(mid, key=lambda r: r[1] - r[0])
    pt = lambda t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    p, q = pt(best[0]), pt(best[1])
    return float(np.hypot(p[0] - q[0], p[1] - q[1])), p, q


def check() -> dict:
    land = shores(0.5)
    isl = abs(area(land["island"]))
    north = water_cut((140, 184), (141, 126), land)
    south = water_cut((162, 325), (183, 388), land)
    assert abs(isl - 21040) < 60, isl
    assert abs(north[0] - 48.8) < 0.3, north
    assert abs(south[0] - 41.9) < 0.3, south
    return {"island_m2": isl, "north": north, "south": south}


if __name__ == "__main__":
    print(check())
