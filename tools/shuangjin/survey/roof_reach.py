"""How far an air move joins Shuangjin's roofs: python -m tools.shuangjin.survey.roof_reach

A roof is its footprint with the widest eaves the survey allows. A link runs from the edge of one eave to the edge of
another. The hero leaves at sprint speed, takes any air steps at the top of the leap, then falls or glides. A link is
refused when a third building on the straight line stands higher than the top of the move. Roof heights come from the
staged meshes and eave heights from the surveyed pitch, so repeat the result against cooked collision before use.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass

import numpy as np

from tools.shuangjin.common.frame import STAGE, load_city
from tools.shuangjin.survey.geom import inside, lot_rect

G = 9.81
RIDGE_CAP = 0.35          # tile and cap above the roof plane
HORIZON = 220.0           # links longer than this are never tried


@dataclass(frozen=True)
class Move:
    """Metres and seconds. glide is metres forward for each metre down, 0 for none. hang is the level distance gained by
    slowing near the top of the leap and steps, 3.2 m for two steps in docs/references/flight-feel."""
    steps: int = 0
    glide: float = 0.0
    speed: float = 5.9
    rise: float = 1.0
    step_run: float = 4.0
    step_rise: float = 1.2
    hang: float = 0.0

    @property
    def top(self) -> float:
        return self.rise + self.steps * self.step_rise

    def reach(self, drop: float) -> float:
        """Level distance to a landing `drop` metres below the take-off, or -1 when it is too high."""
        if self.top + drop < 0:
            return -1.0
        out = self.speed * math.sqrt(2 * self.rise / G) + self.steps * self.step_run + self.hang
        fall = self.speed * math.sqrt(2 * (self.top + drop) / G)
        return out + max(fall, (self.top + drop) * self.glide)


MOVES = {"Leap": Move(), "Leap, glide 4:1": Move(glide=4), "Leap, glide 8:1": Move(glide=8),
         "1 step": Move(1), "1 step, glide 4:1": Move(1, 4),
         "2 steps": Move(2), "2 steps, glide 3:1": Move(2, 3), "2 steps, glide 4:1": Move(2, 4),
         "2 steps, hang, glide 4:1": Move(2, 4, hang=3.2),
         "2 steps, glide 6:1": Move(2, 6), "3 steps, glide 4:1": Move(3, 4),
         "2 steps 25% shorter, glide 4:1": Move(2, 4, step_run=3.0, step_rise=0.9),
         "2 steps 25% longer, glide 4:1": Move(2, 4, step_run=5.0, step_rise=1.5)}


def roofs(city: dict) -> list[dict]:
    def read(path):
        return json.loads((STAGE / path).read_text(encoding="utf-8"))

    tops = {m["name"]: m["max"][2] for g in ("Houses", "Landmarks") for m in read(f"Manifest/{g}.json")["meshes"]}
    ridge: dict[str, float] = {}
    for table in ("houses", "landmarks"):
        for row in read(f"Placements/{table}.json")["rows"]:
            if row["mesh"] in tops and not row["mesh"].endswith(("Fixtures", "Interior")):
                ridge[row["owner"]] = max(ridge.get(row["owner"], -math.inf), row["at"][2] / 100 + tops[row["mesh"]])
    out = []
    island = city["water"]["shore"]["island"]
    for lot in city["lots"]:
        over, roof = lot["eaves"], lot["roof"]
        along = roof["ridge"] == "w"
        half = (lot["d"] if along else lot["w"]) / 2 + min(over[k] for k in ("NS" if along else "EW"))
        poly = np.array(lot_rect(lot, [over[k] for k in "NSEW"]), float)
        eave = ridge[lot["id"]] - RIDGE_CAP - math.tan(math.radians(roof["pitch"])) * half
        out.append({"id": lot["id"], "poly": poly, "ridge": ridge[lot["id"]], "eave": eave,
                    "island": bool(inside(island, lot["e"], lot["s"]))})
    return out


def closest(a: np.ndarray, b: np.ndarray):
    """Shortest line between two separate polygons: length and both ends."""
    best = (math.inf, a[0], b[0])
    for p, q, swap in ((a, b, False), (b, a, True)):
        for v in p:
            for s, t in zip(q, np.roll(q, -1, axis=0)):
                w = s + (t - s) * np.clip((v - s) @ (t - s) / max((t - s) @ (t - s), 1e-9), 0, 1)
                d = float(np.hypot(*(v - w)))
                if d < best[0]:
                    best = (d, w, v) if swap else (d, v, w)
    return best


def gaps(rows: list[dict]):
    """Gap between every near pair and the highest ridge standing on the line between them."""
    n = len(rows)
    gap, wall = np.full((n, n), np.inf), np.full((n, n), -np.inf)
    mid = np.array([r["poly"].mean(0) for r in rows])
    size = np.array([np.hypot(*(r["poly"] - m).T).max() for r, m in zip(rows, mid)])
    for i in range(n):
        for j in range(i + 1, n):
            if np.hypot(*(mid[i] - mid[j])) - size[i] - size[j] > HORIZON:
                continue
            a, b = rows[i]["poly"], rows[j]["poly"]
            d, p, q = closest(a, b)
            if inside(b, *a.T).any() or inside(a, *b.T).any():
                d = 0.0
            gap[i, j] = gap[j, i] = d
            line = p + (q - p) * np.linspace(0.02, 0.98, max(3, int(d / 0.5)))[:, None]
            for k in np.flatnonzero(np.hypot(*(mid - (p + q) / 2).T) < d / 2 + size):
                if k not in (i, j) and rows[k]["ridge"] > wall[i, j] and inside(rows[k]["poly"], *line.T).any():
                    wall[i, j] = wall[j, i] = rows[k]["ridge"]
    return gap, wall


def links(rows, gap, wall, move: Move) -> np.ndarray:
    eave = np.array([r["eave"] for r in rows])
    reach = np.array([[move.reach(a - b) for b in eave] for a in eave])
    ok = (gap <= reach) & (wall < eave[:, None] + move.top)
    np.fill_diagonal(ok, False)
    return ok


def spread(ok: np.ndarray, start: int) -> np.ndarray:
    """Every roof reached from one roof."""
    seen = np.zeros(len(ok), bool)
    seen[start] = True
    edge = seen.copy()
    while edge.any():
        edge = ok[edge].any(0) & ~seen
        seen |= edge
    return seen


def main() -> None:
    rows = roofs(load_city())
    gap, wall = gaps(rows)
    island = np.array([r["island"] for r in rows])
    tower = next(i for i, r in enumerate(rows) if r["id"] == "D6-02")
    print(f"{len(rows)} roofs, {island.sum()} on the island, ridges {min(r['ridge'] for r in rows):.1f} to "
          f"{max(r['ridge'] for r in rows):.1f} m above water, tower {rows[tower]['ridge']:.1f} m")
    print(f"narrowest roof gap over the channel {gap[np.ix_(island, ~island)].min():.1f} m")
    print(f"{'move':32}{'level m':>8}{'climb m':>8}{'no exit':>8}{'two-way':>8}{'groups':>7}{'tower':>6}{'to island':>10}")
    for name, move in MOVES.items():
        ok = links(rows, gap, wall, move)
        out = np.array([spread(ok, i) for i in range(len(rows))])
        two_way = out & out.T
        print(f"{name:32}{move.reach(0):8.1f}{move.top:8.1f}{(~ok.any(1)).sum():8}{two_way.sum(1).max():8}"
              f"{len(np.unique(two_way, axis=0)):7}{out[tower].sum():6}{(ok[~island][:, island].any(1)).sum():10}")


if __name__ == "__main__":
    main()
