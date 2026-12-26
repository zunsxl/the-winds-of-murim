"""One coordinate frame for every Shuangjin builder.

Plan     E, S metres from the north-west corner of the 450 x 550 m envelope, height in metres above water.
Unreal   X = east, Y = south, Z = up, centimetres, origin at the envelope centre. Plan rotation is clockwise = +yaw.
Blender  x = east, y = NORTH, z = up, metres. The FBX import maps Blender (x, y, z) to Unreal (x, -y, z) * 100.
Lot      Origin at the footprint centre on the finished ground floor. Local north is Blender +y before yaw.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PLAN_HTML = ROOT / "docs/atlas/cities/shuangjin/plan/index.html"
SOURCE = ROOT / "ArtSource/Shuangjin/Crossings"
STAGE = ROOT / "Staging/Crossings"
ENVELOPE = (450.0, 550.0)
CENTRE = (225.0, 275.0)


def ue(e: float, s: float, h: float = 0.0) -> tuple[float, float, float]:
    """Plan metres to Unreal centimetres."""
    return ((e - CENTRE[0]) * 100.0, (s - CENTRE[1]) * 100.0, h * 100.0)


def plan(x: float, y: float, z: float = 0.0) -> tuple[float, float, float]:
    """Unreal centimetres to plan metres."""
    return (x / 100.0 + CENTRE[0], y / 100.0 + CENTRE[1], z / 100.0)


def world_bl(e: float, s: float, h: float = 0.0) -> tuple[float, float, float]:
    """Plan metres to city-origin Blender metres, for meshes modelled in place."""
    return (e - CENTRE[0], CENTRE[1] - s, h)


def lot_to_plan(lot: dict, de: float, ds: float) -> tuple[float, float]:
    """A point given in lot-local east/south metres, rotated clockwise into the plan."""
    r = math.radians(lot["yaw"])
    return (lot["e"] + de * math.cos(r) - ds * math.sin(r), lot["s"] + de * math.sin(r) + ds * math.cos(r))


LOT_KEYS = ("id", "use", "e", "s", "w", "d", "yaw", "storeys", "door", "te", "ts")


def load_plan() -> dict:
    """The governing Study 02 dataset, read from the published drawing. Never retype its numbers."""
    text = PLAN_HTML.read_text(encoding="utf-8")
    match = re.search(r'<script id="dataset" type="application/json">(.*?)</script>', text, re.S)
    if match is None:
        raise RuntimeError("Study 02 dataset missing from the plan drawing")
    data = json.loads(match.group(1))
    data["lots"] = [dict(zip(LOT_KEYS, row)) for row in data["lots"]]
    if len(data["lots"]) != 213:
        raise RuntimeError(f"Expected 213 footprints, found {len(data['lots'])}")
    return data


def load_city() -> dict:
    """The resolved survey (levels, seats, edges). Produced by tools/shuangjin/survey."""
    return json.loads((SOURCE / "city.json").read_text(encoding="utf-8"))


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=False) + "\n",
                    encoding="utf-8", newline="\n")
