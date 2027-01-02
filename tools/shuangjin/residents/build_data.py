"""Writes Content/Data/Residents.json from places.json and the eye facts that the import measured.

  python -B -m tools.shuangjin.residents.build_data            eye facts from Staging/Characters/Residents/eyes.json
  python -B -m tools.shuangjin.residents.build_data --check    exit 1 if the file on disk is out of date

Without eyes.json the eye centres come from the posed GLB files and every full look is the STAND_IN. The build says so
and exits 2, so that nobody takes the stand-in for a measurement.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PLACES, BODIES = HERE / "places.json", HERE / "bodies.json"
EYES = ROOT / "Staging/Characters/Residents/eyes.json"
OUT = ROOT / "Content/Data/Residents.json"
ATTENTION = {"noticeCm": 800, "halfViewDeg": 75, "maxLookers": 3, "lookSec": [2.5, 5.0], "restSec": [6.0, 14.0]}
STAND_IN = {"in": 25, "out": 25, "up": 20, "down": 20}  # not measured
NO_CONTACT_SHADOW = {19}
MAX_BYTES = 65536


def number(value, low, high, name):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{name} is {value!r}, expected {low} to {high}")
    return value


def point(value, name, reach):
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError(f"{name} needs three numbers")
    return [round(number(v, -reach, reach, name), 2) for v in value]


def measured(path):
    """{id: {"eyes": ..., "contactShadow": ...}} from the import's report. Accepts a list or a table by key."""
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = data.get("residents", data.get("people", data)) if isinstance(data, dict) else data
    if isinstance(rows, dict):
        rows = [{"key": key, **row} for key, row in rows.items() if isinstance(row, dict)]
    return {row["key"]: row for row in rows}


def eye_facts(row, name):
    eyes = row.get("eyes", row)
    look = eyes["lookDeg"]
    left, right = (point(eyes[k], f"{name} {k}", 300) for k in ("leftCm", "rightCm"))
    if left[0] <= right[0]:
        raise ValueError(f"{name}: the left eye must lie at the larger x of the mesh")
    return {"leftCm": left, "rightCm": right,
            "lookDeg": {k: round(number(look[k], 1, 60, f"{name} look {k}"), 2) for k in ("in", "out", "up", "down")}}


def build(places, bodies, eyes):
    """The finished table. `eyes` is None for the stand-in."""
    if sorted(p["id"] for p in places) != list(range(1, 25)) or len({p["key"] for p in places}) != 24:
        raise ValueError("places.json must hold the ids 1 to 24 once each, with 24 different keys")
    rows = []
    for place in sorted(places, key=lambda p: p["id"]):
        key, name = place["key"], f"{place['id']:02d} {place['key']}"
        if bodies[key]["id"] != place["id"]:
            raise ValueError(f"{name}: the key belongs to {bodies[key]['id']}")
        if place["district"] != f"D{(place['id'] - 1) // 4 + 1}" or not re.fullmatch(r"[\x20-\x7e]{8,160}", place["place"]):
            raise ValueError(f"{name}: wrong home district or place text")
        if eyes is None:
            left, right = bodies[key]["bindEyesCm"]
            facts, shadow = eye_facts({"leftCm": left, "rightCm": right, "lookDeg": STAND_IN}, name), None
        else:
            facts, shadow = eye_facts(eyes[key], name), eyes[key].get("contactShadow")
        wanted = place["id"] not in NO_CONTACT_SHADOW
        if shadow is not None and shadow is not wanted:
            raise ValueError(f"{name}: the import wants contactShadow {shadow}, the contract {wanted}")
        rows.append({"id": place["id"], "key": key, "district": place["district"], "place": place["place"],
                     "feetCm": point(place["feetCm"], name, 100000),
                     "yawDeg": round(number(place["yawDeg"], -180, 180, name), 1), "eyes": facts, "contactShadow": wanted})
    return {"schemaVersion": 1, "attention": ATTENTION, "residents": rows}


def text(data):
    """One person per line, so that a moved person is a one-line change."""
    head = json.dumps({"schemaVersion": data["schemaVersion"], "attention": data["attention"]})[:-1]
    out = head + ', "residents": [\n' + ",\n".join(json.dumps(r) for r in data["residents"]) + "\n]}\n"
    if len(out.encode()) > MAX_BYTES or json.loads(out) != data:
        raise ValueError("Residents.json is over 64 KiB or does not read back")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    eyes = measured(EYES) if EYES.is_file() else None
    out = text(build(json.loads(PLACES.read_text(encoding="utf-8"))["places"],
                     json.loads(BODIES.read_text(encoding="utf-8"))["people"], eyes))
    if args.check:
        same = OUT.is_file() and OUT.read_text(encoding="utf-8") == out
        print("Residents.json is " + ("up to date" if same else "OUT OF DATE, run build_data"))
        return 0 if same and eyes else 1
    OUT.write_text(out, encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)}, {len(out)} bytes")
    if eyes is None:
        print("STAND-IN eye angles: Staging/Characters/Residents/eyes.json does not exist yet")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
