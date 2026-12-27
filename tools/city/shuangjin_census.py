"""Exact Shuangjin build census and the independently retained district minima."""

from __future__ import annotations

from collections import Counter
from typing import Mapping, Sequence

# v0.2.16 SJ0216, D1 through D6. These are usable-content requirements.
# Register subsequent additions in EXPECTED without changing the floor.
MINIMUM = {
    "Standing": (66, 102, 60, 66, 112, 34),
    "Lots": (69, 104, 60, 66, 112, 34),
    "Spaces": (120, 196, 122, 132, 208, 66),
    "Fronts": (30, 60, 18, 38, 15, 12),
    "Doors": (65, 94, 60, 64, 109, 34),
    "GroundLinks": (21, 24, 7, 7, 11, 10),
    "Connectives": (19, 30, 21, 20, 25, 16),
    "Stalls": (46, 112, 32, 52, 28, 20),
    "Scenes": (36, 63, 36, 41, 50, 24),
    "Cover": (76, 113, 68, 78, 114, 39),
}

# SJ0220 includes all six districts and the four shrine crest houses.
EXPECTED = {
    **MINIMUM,
    "Standing": (71, 105, 65, 72, 112, 38),
    "Lots": (74, 107, 65, 72, 112, 38),
    "Spaces": (126, 200, 130, 143, 208, 70),
    "Fronts": (34, 62, 20, 41, 15, 14),
    "Doors": (67, 96, 64, 69, 109, 36),
    "Cover": (81, 116, 73, 84, 114, 43),
    "GroundLinks": (23, 24, 7, 7, 11, 10),
}
# City-wide sums of the six districts.
TOTALS = {kind: sum(values) for kind, values in EXPECTED.items()}


def count_errors(
    counts: Mapping[str, Sequence[int]],
    expected: Mapping[str, Sequence[int]] = EXPECTED,
) -> list[str]:
    """Check every district even when the city totals are unchanged."""
    errors = []
    for kind, minima in MINIMUM.items():
        values = counts[kind]
        if len(values) != 6 or len(expected[kind]) != 6:
            errors.append(f"{kind} must include D1 through D6")
            continue
        for district, (n, floor, want) in enumerate(zip(values, minima, expected[kind]), 1):
            if n < floor:
                errors.append(f"D{district} {kind}: {n} below minimum {floor}")
            if n != want:
                errors.append(f"D{district} {kind}: expected {want}, got {n}")
        if sum(values) < sum(minima):
            errors.append(f"City {kind} below minimum {sum(minima)}")
        if sum(values) != sum(expected[kind]):
            errors.append(f"City {kind} expected {sum(expected[kind])}, got {sum(values)}")
    return errors


def _census_categories(kind, row):
    """Name every census count that one indexed row contributes to."""
    if kind in EXPECTED:
        yield kind
    if kind == "Lots":
        if row["kind"] in ("Modular", "Landmark"):
            yield "Standing"
        if row["apertureKind"] == "OpenStorefront":
            yield "Fronts"
    elif kind == "Links" and row["kind"] not in ("air", "hub", "canal"):
        yield "GroundLinks"


def _tally_rows(rows, lots, district_by_id):
    """Count rows by district and report any row filed outside its own district."""
    counts = {kind: [0] * 6 for kind in EXPECTED}
    errors = []
    for kind, records in rows.items():
        for row in records:
            key = row["doorId" if kind == "Doors" else "id"]
            district = district_by_id[key]
            for category in _census_categories(kind, row):
                counts[category][district - 1] += 1
            if "districtId" in row and not row["districtId"].startswith(f"D{district}_"):
                errors.append(f"{key} on wrong district page")
            if kind in ("Spaces", "Doors") and (
                row["buildingId"] not in lots or district_by_id.get(row["buildingId"]) != district
            ):
                errors.append(f"{key} has missing or out-of-district building")
    return counts, errors


def _summary_errors(rows, lots, modular, counts, buildings, doors):
    """Compare the totals published in both index files with the indexed rows."""
    summary = {
        "standingBuildingCount": sum(counts["Standing"]),
        "openStorefrontCount": sum(counts["Fronts"]),
        "openAirStructureCount": sum(lot["kind"] == "OpenAir" for lot in lots.values()),
        "modularRoomCount": sum(row["buildingId"] in modular for row in rows["Spaces"]),
        "connectiveCount": len(rows["Connectives"]),
        "stallCount": len(rows["Stalls"]),
        "sceneCount": len(rows["Scenes"]),
        "berthCount": len(rows["Berths"]),
        "hubCount": sum(row["kind"] == "hub" for row in rows["Links"]),
    }
    errors = [
        f"{field} does not match the indexed rows ({value})"
        for field, value in summary.items()
        if buildings.get(field) != value
    ]
    if doors.get("doorCount") != len(rows["Doors"]):
        errors.append("doorCount does not match the indexed rows")
    return errors


def _building_errors(rows, lots, modular, rooms):
    """Check that each standing building owns its rooms, air return, cover and public entry."""
    errors = []
    covered = Counter(row["ownerId"] for row in rows["Cover"])
    returns = Counter(row["ownerId"] for row in rows["Links"] if row["kind"] == "air")
    entries = Counter(row["buildingId"] for row in rows["Doors"] if row["from"].startswith("PUB_"))
    standing = {key for key, lot in lots.items() if lot["kind"] in ("Modular", "Landmark")}
    if set(rooms.values()) != standing:
        errors.append("Every standing building must have rooms and only standing buildings may own rooms")
    # Each building returns to its district. A single further link takes
    # that district back home. A duplicate cannot stand in for a missing link.
    if returns != Counter(standing | {f"D{n}" for n in range(1, 7)}):
        errors.append("Expected one air return per building and one home link per district")
    for key in sorted(standing):
        if key in modular and covered[key] != 1:
            errors.append(f"{key} needs one cover")
        if entries[key] != int(lots[key]["apertureKind"] == "WorkingDoor"):
            errors.append(f"{key} inconsistent primary access")
    return errors


def _door_errors(doors, rooms):
    """Check that each door joins rooms of its own building, or a public way to one."""
    errors = []
    for door in doors:
        owner = door["buildingId"]
        public = door["from"].startswith("PUB_")
        if rooms.get(door["to"]) != owner or (not public and rooms.get(door["from"]) != owner):
            errors.append(f"{door['doorId']} does not connect rooms of {owner}")
    return errors


def validate_pages(rows, district_by_id, buildings, doors):
    """Reconcile indexed row counts, ownership and primary access before export."""
    required = ("Lots", "Spaces", "Cover", "Doors", "Links", "Connectives", "Stalls", "Scenes", "Berths")
    missing = [kind for kind in required if not rows.get(kind)]
    if missing:
        return [f"Missing census pages for {missing}"]
    lots = {row["id"]: row for row in rows["Lots"]}
    modular = {key for key, lot in lots.items() if lot["kind"] == "Modular"}
    counts, errors = _tally_rows(rows, lots, district_by_id)
    errors.extend(count_errors(counts))
    errors.extend(_summary_errors(rows, lots, modular, counts, buildings, doors))
    rooms = {row["id"]: row["buildingId"] for row in rows["Spaces"]}
    errors.extend(_building_errors(rows, lots, modular, rooms))
    errors.extend(_door_errors(rows["Doors"], rooms))
    return errors
