"""Quantity floors and exact page totals for Shuangjin's schema 3 layout."""
from collections import Counter, defaultdict

from city_coverage import GROUND_LINK_KINDS


# Approved v0.2.16 city, in district order. Quantities with no district quota
# (e.g. berths) are checked against the city minimum and their actual owners.
FLOORS = {
    "Standing": (66, 102, 60, 66, 112, 34),
    "Lots": (69, 104, 60, 66, 112, 34),
    "Spaces": (120, 196, 122, 132, 208, 66),
    "Doors": (65, 94, 60, 64, 109, 34),
    "Fronts": (30, 60, 18, 38, 15, 12),
    "Ground": (21, 24, 7, 7, 11, 10),
    "Connectives": (19, 30, 21, 20, 25, 16),
    "Stalls": (46, 112, 32, 52, 28, 20),
    "Scenes": (36, 63, 36, 41, 50, 24),
    "Cover": (76, 113, 68, 78, 114, 39),
}
CITY_FLOORS = {**{key: sum(row) for key, row in FLOORS.items()}, "Berths": 84}
# Exact targets for this build, declared independently of the compiled pages.
EXPECTED = {
    **FLOORS,
    "Standing": (71, 105, 60, 66, 112, 34),
    "Lots": (74, 107, 60, 66, 112, 34),
    "Spaces": (126, 200, 122, 132, 208, 66),
    "Doors": (67, 96, 60, 64, 109, 34),
    "Fronts": (34, 62, 18, 38, 15, 12),
    "Cover": (81, 116, 68, 78, 114, 39),
    "Ground": (23, 24, 7, 7, 11, 10),
    "Air": (72, 106, 61, 67, 113, 35),
    "Hubs": (3, 4, 2, 3, 2, 2),
    "Canals": (2, 1, 0, 0, 0, 0),
    "Berths": (53, 20, 0, 0, 0, 11),
}


def quantity_errors(kind, actual, expected):
    """A valid new issue can surrender surplus but cannot lower the floor."""
    errors = []
    if kind in CITY_FLOORS and sum(actual) < CITY_FLOORS[kind]:
        errors.append(f"City {kind} below floor {CITY_FLOORS[kind]}")
    for d, (count, exact) in enumerate(zip(actual, expected, strict=True), 1):
        if kind in FLOORS and count < FLOORS[kind][d - 1]:
            errors.append(f"D{d} {kind} below floor {FLOORS[kind][d - 1]}")
        if count != exact:
            errors.append(f"D{d} {kind} {count} != {exact}")
    return errors


def census_errors(tables, district, buildings, doors):
    """Reconcile both headers with the indexed rows and the lots they serve."""
    errors = []
    lots = {row["id"]: row for row in tables["Lots"]}
    standing = {k for k, v in lots.items() if v["kind"] != "OpenAir"}
    fronts = {k for k, v in lots.items() if v["apertureKind"] == "OpenStorefront"}
    groups = {name: [r["doorId" if name == "Doors" else "id"] for r in rows]
              for name, rows in tables.items() if name != "Links"}
    groups.update(Standing=standing, Fronts=fronts)
    for name, kinds in (("Air", {"air"}), ("Hubs", {"hub"}), ("Ground", GROUND_LINK_KINDS), ("Canals", {"canal"})):
        groups[name] = [r["id"] for r in tables["Links"] if r["kind"] in kinds]
    if sum(len(groups[k]) for k in ("Air", "Hubs", "Ground", "Canals")) != len(tables["Links"]):
        errors.append("Unclassified city link")
    for name, exact in EXPECTED.items():
        counts = Counter(district[k] for k in groups.get(name, ()))
        errors.extend(quantity_errors(name, [counts[d] for d in range(1, 7)], exact))

    rooms = {r["id"]: r["buildingId"] for r in tables["Spaces"]}
    modular = {k for k, v in lots.items() if v["kind"] == "Modular"}
    for field, expected in (
        ("standingBuildingCount", len(standing)), ("openAirStructureCount", len(lots) - len(standing)),
        ("openStorefrontCount", len(fronts)), ("modularRoomCount", sum(b in modular for b in rooms.values())),
        ("hubCount", len(groups["Hubs"])), ("connectiveCount", len(tables["Connectives"])),
        ("stallCount", len(tables["Stalls"])), ("sceneCount", len(tables["Scenes"])),
        ("berthCount", len(tables["Berths"])), ("motionCategoryCount", 16),
    ):
        if buildings.get(field) != expected:
            errors.append(f"{field} != {expected}")
    if doors.get("doorCount") != len(tables["Doors"]):
        errors.append("doorCount disagrees with indexed doors")

    levels = defaultdict(set)
    room_counts = Counter(rooms.values())
    open_spaces = set()
    for row in tables["Spaces"]:
        bid = row["buildingId"]
        levels[bid].add(row["floor"])
        if row["hasOpenFrontCounter"]:
            open_spaces.add(row["id"])
        if bid not in standing or district[row["id"]] != district[bid]:
            errors.append(f"{row['id']} has no local standing owner")
    if set(levels) != standing:
        errors.append("Standing lots and furnished buildings differ")
    if open_spaces != {bid + "_Sp_01" for bid in fronts}:
        errors.append("Open bays and ground-floor counters differ")
    for bid in modular:
        if levels[bid] != set(range(room_counts[bid])):
            errors.append(f"Repeated or missing floor for {bid}")
    for row in tables["Doors"]:
        bid = row["buildingId"]
        if (bid not in standing or district[row["doorId"]] != district[bid] or rooms.get(row["to"]) != bid
                or (not row["from"].startswith("PUB_") and rooms.get(row["from"]) != bid)):
            errors.append(f"Invalid doorway ownership {row['doorId']}")
    entries = Counter(r["buildingId"] for r in tables["Doors"] if r["from"].startswith("PUB_"))
    if entries != Counter(standing - fronts):
        errors.append("Public working doors must belong one apiece to closed buildings")
    upper = Counter(r["buildingId"] for r in tables["Doors"] if not r["from"].startswith("PUB_"))
    if any(upper[k] != int(k in fronts and len(levels[k]) > 1) for k in modular):
        errors.append("Upper working doors disagree with open multi-storey shops")
    arcades = {r["id"] for r in tables["Connectives"] if r["subfamily"] == "MarketArcade"}
    owners = {r["ownerId"] for r in tables["Cover"]}
    if owners != lots.keys() | arcades or any(district.get(r["ownerId"]) != district[r["id"]] for r in tables["Cover"]):
        errors.append("Missing or displaced shelter")
    air = {r["id"]: r for r in tables["Links"] if r["kind"] == "air"}
    for bid in standing:
        key = "LNK_Air_" + bid
        if key not in air or air[key]["ownerId"] != bid or district[key] != district[bid]:
            errors.append(f"Missing local air return for {bid}")
    return errors
