"""Collects one landmark's meshes, rooms, doors, lights and effects, and resolves its seat in the survey."""
from __future__ import annotations

import math

from tools.shuangjin.common import frame
from tools.shuangjin.common.meshkit import Mesh

GROUP = "Landmarks"
# Provisional seats, used only until the survey file exists: floor, then mean grade N S E W
SEATS = {"D1-01": (2.3, 2, 2, 2, 2), "D2-01": (4.3, 4, 4, 4, 4), "D3-01": (8.6, 8.4, 8, 8.2, 8), "D3-02": (9.2, 9, 8.6, 9, 8.8),
         "D4-01": (10.8, 12, 10.6, 11.4, 10.4), "D4-02": (10.9, 10.4, 10.2, 11.2, 10), "D6-01": (22.6, 22, 22, 22.2, 21.8),
         "D6-02": (24, 23.4, 23.8, 24, 23.4)}
YAW = {"E": 0.0, "S": 90.0, "W": 180.0, "N": -90.0}       # Unreal yaw pointing out of that side on a yaw-0 lot
OUT = {"E": (1, 0), "S": (0, -1), "W": (-1, 0), "N": (0, 1)}
JYAW = {"S": 0.0, "E": 90.0, "N": 180.0, "W": -90.0}      # joinery yaw facing that side


class Landmark:
    def __init__(self, lot_id: str, name: str):
        self.id, self.name = lot_id, name
        try:
            city = frame.load_city()
            lot = next(x for x in city["lots"] if x["id"] == lot_id)
            self.floor, g = float(lot["floor"]), lot["grade"]
            self.low = float(lot["gradeMin"]) - self.floor
            self.surveyed = True
        except (FileNotFoundError, StopIteration, KeyError):
            lot = next(x for x in frame.load_plan()["lots"] if x["id"] == lot_id)
            s = SEATS[lot_id]
            self.floor, g = s[0], dict(zip("NSEW", s[1:]))
            self.low = min(s[1:]) - s[0] - .2
            self.surveyed = False
        self.lot = lot
        self.grade = {k: float(v) - self.floor for k, v in g.items()}   # ground on each side, relative to the floor
        self.w, self.d = lot["w"], lot["d"]
        self.parts: dict[str, Mesh] = {}
        self.rooms, self.doors, self.lights, self.effects = [], [], [], []
        self.counters, self.workbays, self.hooks, self.steps = [], [], [], None
        self.views: list[dict] = []
        self.roofs: list = []        # (roof, x0, x1, y0, y1) regions checked for timber poking through the tiles
        self.trade = self.family = ""
        self._ids: dict[str, int] = {}

    def mesh(self, part: str) -> Mesh:
        if part not in self.parts:
            self.parts[part] = Mesh(f"SM_{self.name}_{part}")
        return self.parts[part]

    # -- positions
    def ue(self, x, y, z):
        e, s = frame.lot_to_plan(self.lot, x, -y)
        return [round(v, 2) for v in frame.ue(e, s, self.floor + z)]

    # -- records
    def room(self, key, storey, floor, clear, rect, purpose, openings=(), lit=False, keep=(), **extra):
        """rect is (x0, x1, y0, y1). openings: dicts with kind, side, x, y, width, sill, head and optional keepout depth."""
        x0, x1, y0, y1 = rect
        ops, spans = [], {k: [] for k in "NSEW"}
        for o in openings:
            wide, side = o["width"], o["side"]
            depth = o.get("depth", 1.4 if o["kind"] in ("door", "open", "stair") else .6)
            ox, oy = -OUT[side][0], -OUT[side][1]
            hx, hy = abs(oy) * wide / 2, abs(ox) * wide / 2
            ax, ay = o["x"], o["y"]
            kx = sorted((ax - hx, ax + hx, ax - hx + ox * depth, ax + hx + ox * depth))
            ky = sorted((ay - hy, ay + hy, ay - hy + oy * depth, ay + hy + oy * depth))
            ops.append({"kind": o["kind"], "side": side, "at": [r(ax), r(-ay)], "width": r(wide), "sill": r(o.get("sill", 0)), "head": r(o.get("head", 2.5)),
                        "keepout": [r(kx[0]), r(-ky[-1]), r(kx[-1]), r(-ky[0])], "paper": bool(o.get("paper", False))})
            c = ax if side in "NS" else ay
            spans[side].append((c - wide / 2 - .12, c + wide / 2 + .12, o.get("sill", 0)))
        runs = []
        for side in "NSEW":
            lo, hi = (x0, x1) if side in "NS" else (y0, y1)
            cuts = sorted({lo, hi, *[min(max(v, lo), hi) for s in spans[side] for v in s[:2]]})
            for a, b in zip(cuts, cuts[1:]):
                free = min([s[2] for s in spans[side] if s[0] < (a + b) / 2 < s[1]] + [clear - .15])
                if b - a < .5 or free < .5:
                    continue
                f = {"N": ([a, -y1], [b, -y1]), "S": ([a, -y0], [b, -y0]), "E": ([x1, -b], [x1, -a]), "W": ([x0, -b], [x0, -a])}[side]
                runs.append({"side": side, "from": [r(v) for v in f[0]], "to": [r(v) for v in f[1]], "free": r(free)})
        self.rooms.append({"id": f"{self.id}_{key}", "storey": storey, "floor": r(floor), "ceiling": r(clear), "rect": [r(x0), r(-y1), r(x1), r(-y0)],
                           "purpose": purpose, "openings": ops, "runs": runs, "lit": lit,
                           "keep": [[r(a), r(-d), r(b), r(-c)] for a, b, c, d in keep], **extra})

    def door(self, kind, leaf, x, y, z, side, width, variant, slide=None, wall=None):
        """x, y is the middle of the opening. wall: thickness of the solid_bay it stands in. Swung leaves then hang on the inner face of its
        frame, where nothing stands beside the hinges, instead of in the middle of the wall."""
        if wall:
            x, y = (c - o * ((wall + .07) / 2 + .003) for c, o in zip((x, y), OUT[side]))
        self._ids[kind] = self._ids.get(kind, 0) + 1
        if variant == "Sliding" and slide > 0:
            leaf += "_L"        # handles on the stile that leads when it closes
        row = {"id": f"{self.id}_{kind}_{self._ids[kind]:02d}", "lot": self.id, "leaf": leaf, "at": self.ue(x, y, z),
               "yaw": YAW[side] + self.lot["yaw"], "width": width, "variant": variant}
        if slide:
            row["slide"] = slide
        self.doors.append(row)

    def light(self, kind, x, y, z, lumens, radius, kelvin=2400, shadow=False, source=8):
        self.lights.append({"at": self.ue(x, y, z), "kind": kind, "lumens": lumens, "radius": radius, "kelvin": kelvin, "shadow": shadow,
                            "owner": self.id, "sourceRadius": source})

    def effect(self, kind, x, y, z, extent=None):
        row = {"kind": kind, "at": self.ue(x, y, z), "owner": self.id}
        if extent:
            row["extent"] = extent
        self.effects.append(row)

    def hook(self, kind, x, y, z, faces):
        self.hooks.append({"kind": kind, "at": [r(x), r(-y), r(z)], "faces": faces})

    def pokes(self):
        """Points of walls and frame that stand proud of the tiles inside a registered roof region."""
        import numpy as np
        out = []
        for part, m in self.parts.items():
            if part == "Roof":
                continue
            p = np.vstack(m.v)
            idx = [i for i, s in enumerate(m.slots) if not s.startswith(("Tile", "Brick"))]
            from tools.shuangjin.arch.landmarks.kit import slots_of
            q = p[np.isin(slots_of(m), idx)]
            for roof, x0, x1, y0, y1 in self.roofs:
                k = q[(q[:, 0] > x0) & (q[:, 0] < x1) & (q[:, 1] > y0) & (q[:, 1] < y1)]
                if len(k):
                    t = np.array([float(roof.top(a, b)) for a, b in k[:, :2]])
                    k = k[(k[:, 2] > t + .16) & (k[:, 2] < t + .9)]
                    out += [(part, *(round(float(c), 1) for c in v)) for v in k]
        return sorted(set(out))

    def view(self, name, eye, target, lens=70, **k):
        self.views.append({"name": name, "eye": eye, "target": target, "lens": lens, **k})

    def record(self):
        return {"lot": self.id, "family": "landmark", "trade": self.trade, "upkeep": self.lot.get("upkeep", ""), "frontage": self.lot.get("frontage", ""),
                "floor": r(self.floor), "rooms": self.rooms, "counters": self.counters, "workbays": self.workbays, "hooks": self.hooks, "steps": self.steps}


def r(v):
    return round(float(v), 3)
