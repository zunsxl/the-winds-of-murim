"""Read and check the placement tables. Plain Python, so faults show up before Unreal starts.

  python tools/shuangjin/engine/tables.py        prints row counts and every problem found
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.shuangjin.common.frame import STAGE  # noqa: E402

PREFIXES = ("lights", "doors", "effects", "berths")
LIGHT_KINDS = ("Threshold", "Room", "Street", "Hearth", "Beacon", "Fill", "Window")
EFFECT_KINDS = ("Chimney", "Cooking", "Incense", "Dust", "Drip", "Drain", "Splash", "Floaters", "Hearth", "Beacon")
VARIANTS = {"SingleHinged": "SingleHinged", "DoubleHinged": "DoubleHinged", "Sliding": "SlidingLattice",
            "SlidingLattice": "SlidingLattice", "CourtyardGate": "CourtyardGate"}
STRIP_HALF_CM = 75.0  # longest half length of one piece of a turned drip line
REACH_CM = 700000.0  # Vista ridges may stand far outside the city.


def manifest_rows():
    out = {}
    for path in sorted((STAGE / "Manifest").glob("*.json")):
        try:
            for row in json.loads(path.read_text(encoding="utf-8"))["meshes"]:
                out[row["name"]] = row
        except ValueError:
            pass
    return out


def finite(values, count=3):
    return isinstance(values, (list, tuple)) and len(values) == count and all(
        type(v) in (int, float) and math.isfinite(v) and abs(v) < REACH_CM for v in values)


def cone_fault(row):
    cone = row.get("cone")
    if not finite(cone) or not (-180 <= cone[0] <= 180 and -90 < cone[1] < 0 and 0 < cone[2] <= 80):
        return "invalid inward light cone"
    power = [row[key] for key in ("lumens", "diffuse") if key in row]
    if not finite(power, 1) or power[0] <= 0 or ("diffuse" in row and row["kind"] != "Window"):
        return "invalid cone intensity"
    if not finite([row.get("radius"), row.get("kelvin")], 2) or min(row["radius"], row["kelvin"]) <= 0:
        return "invalid cone radius or temperature"
    return None


def _row_fault(kind, row, known, doors):
    """Return the first fault. Doors with valid positions reserve their IDs across tables."""
    if not finite(row.get("at")):
        return "bad position"
    if kind in ("mesh", "berths") and row.get("mesh") not in known:
        return f"no manifest row for {row.get('mesh')}"
    if kind == "lights":
        if row.get("kind") not in LIGHT_KINDS:
            return f"unknown light kind {row.get('kind')}"
        if row["kind"] == "Window" or "cone" in row or "diffuse" in row:
            return cone_fault(row)
    if kind == "effects" and row.get("kind") not in EFFECT_KINDS:
        return f"unknown effect kind {row.get('kind')}"
    if kind == "doors":
        fault = None
        if row.get("variant") not in VARIANTS:
            fault = f"unknown door variant {row.get('variant')}"
        elif row.get("leaf") not in known:
            fault = f"no manifest row for leaf {row.get('leaf')}"
        elif row["id"] in doors:
            fault = f"duplicate door {row['id']}"
        doors.add(row.get("id"))
        return fault
    return None


def read():
    """Returns ({'mesh','lights','doors','effects','berths': rows}, problems)."""
    out = {key: [] for key in ("mesh", *PREFIXES)}
    problems, known, doors = [], manifest_rows(), set()
    for path in sorted((STAGE / "Placements").glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as error:
            problems.append(f"{path.name}: unreadable ({error})")
            continue
        kind = next((p for p in PREFIXES if path.stem == p or path.stem.startswith(p + "_")), "mesh")
        for index, row in enumerate(data.get("rows", [])):
            where = f"{path.name}[{index}]"
            fault = _row_fault(kind, row, known, doors)
            if kind == "effects" and isinstance(row.get("extent"), (int, float)):
                row["extent"] = [row["extent"]] * 3
            if fault:
                problems.append(f"{where}: {fault}")
            else:
                out[kind].append({**row, "table": path.stem, "group": known.get(row.get("mesh"), {}).get("group", "")})
    placed = {row["mesh"] for row in out["mesh"]}
    out["mesh"] += [{"mesh": name, "at": [0, 0, 0], "yaw": 0, "table": "terrain", "group": "Terrain", "owner": "ground"}
                    for name, row in known.items() if row["group"] == "Terrain" and name not in placed]  # modelled in place
    out["effects"] = [piece for row in out["effects"] for piece in along_world_axes(row)]
    return out, problems


def along_world_axes(row):
    """The emitters only take world-axis boxes. Cut a turned strip into short boxes that stay on its line."""
    yaw = math.radians(row.get("yaw", 0.0))
    if abs(math.sin(2 * yaw)) < 1e-3 and abs(math.cos(yaw)) > .5 or "extent" not in row:
        return [row]
    c, s = math.cos(yaw), math.sin(yaw)
    hx, hy, hz = row["extent"]
    long_x, half, thin = hx >= hy, max(hx, hy), min(hx, hy)
    ux, uy = (c, s) if long_x else (-s, c)
    count = 1 if min(abs(ux), abs(uy)) < 1e-3 else max(1, math.ceil(half / STRIP_HALF_CM))
    piece = half / count
    box = [abs(ux) * piece + abs(uy) * thin, abs(uy) * piece + abs(ux) * thin, hz]
    x, y, z = row["at"]
    steps = [(2 * i + 1 - count) * piece for i in range(count)]
    return [{**row, "at": [x + ux * d, y + uy * d, z], "extent": box, "yaw": 0.0} for d in steps]


def occupied_lots():
    """Lots with somebody home after dark, or None while Dressing has not said."""
    path = STAGE / "Placements/occupied.json"
    if not path.is_file():
        return None
    return set(json.loads(path.read_text(encoding="utf-8"))["lots"])


def summary(problems, limit=40):
    kinds = {}
    for text in problems:
        key = text.split(":", 1)[1].strip()
        kinds.setdefault((text.split("[")[0], key), []).append(text)
    lines = [f"{len(group):5d} x {table}: {key}" for (table, key), group in kinds.items()]
    return lines[:limit] + ([f"... {len(lines) - limit} more kinds"] if len(lines) > limit else [])


def main() -> int:
    rows, faults = read()
    print({key: len(some) for key, some in rows.items()})
    print("\n".join(summary(faults)) or "no problems")
    return 1 if faults else 0


if __name__ == "__main__":
    raise SystemExit(main())
