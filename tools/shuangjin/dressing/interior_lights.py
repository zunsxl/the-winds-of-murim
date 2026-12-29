"""Window light and practicals behind the street frontages.

Run python -m tools.shuangjin.dressing.interior_lights after the ordinary light
tables. Read the actual placements so this also works in a clean checkout.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from types import SimpleNamespace

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.dressing import footing, kit, lampfit, passage_lamps, shells, warehouse_lamps, window_light
from tools.shuangjin.dressing import props  # noqa: F401  Registers the furniture's flame anchors.
from tools.shuangjin.dressing.inputs import folder


# Nominal lumens, reach (cm), colour temperature, forward and upward offset
# from the prop's authored flame (m). Keep light clear of the dish or grille.
SOURCES = {
    "Lamp_Floor": (175, 460, 3100, .23, .04),
    "Lamp_Oil": (105, 390, 3000, .10, .17),
    "Candlesticks_Pair": (115, 400, 3050, .08, .12),
    "Candle_Stand": (90, 360, 3050, .05, .08),
    "Brazier": (160, 350, 2950, .05, .17),
    "Stove_Range": (145, 320, 2950, .24, .10),
    "Stove_Clay": (110, 300, 2950, .20, .12),
}
TABLES = frame.STAGE / "Placements"
# Usable lid heights in metres from props/furniture.py. Keep the little
# oil dish on the near plank, clear of the seam between the two boards.
LIDS = {"SM_Chest_Clothes": .538, "SM_Chest_Small": .318}


def bedside(chest):
    offset = footing.rotation(SimpleNamespace(**chest)).apply([0, .075, LIDS[chest["mesh"]]])
    at = chest["at"] + offset * (100 * chest.get("scale", 1))
    return dict(mesh="SM_Lamp_Oil", at=[round(v, 2) for v in at], yaw=chest["yaw"],
                room=chest["room"], owner=chest["owner"], role="bedside", dry=True, solid=False, cull=4000)


def practical(prop, room, lot):
    """Fit a small task light without taking a shadow slot or moving far from its wick."""
    name = prop["mesh"].removeprefix("SM_")
    lumens, radius, kelvin, forward, lift = SOURCES[name]
    x, y, z = kit.REG[name]["meta"]["light"]
    local = np.array([x, -y, z]) * prop.get("scale", 1) + [0, forward, lift]
    point = prop["at"] + 100 * footing.rotation(SimpleNamespace(**prop)).apply(local)
    kind = "Hearth" if name in ("Brazier", "Stove_Range", "Stove_Clay") else "Room"
    row = dict(owner=lot["id"], room=room["id"], fixture=name, at=point.tolist(), kind=kind,
               lumens=lumens, kelvin=kelvin, radius=radius, sourceRadius=16, shadow=False)
    if lampfit.room_of(lot, row)[0]["id"] != room["id"]:
        return None
    best, _, _, height, _ = lampfit.fit(row, shifts=(.4,))
    if best is None:
        return None
    _, _, x, y, reach, power, _, _ = best
    at = frame.ue(*frame.lot_to_plan(lot, x, y), lot["floor"] + height)
    row.update(at=[round(v, 1) for v in at], lumens=math.floor(power), radius=round(100 * reach))
    return row


def _read(name, base=TABLES):
    return json.loads((base / f"{name}.json").read_text(encoding="utf-8"))


def compose():
    occupied = set(_read("occupied")["lots"])
    lots = {lot["id"]: lot for lot in frame.load_city()["lots"] if lot["family"] != "shed"}
    existing = _read("lights_dressing")["rows"] + _read("lights_landmarks", folder("Placements"))["rows"]
    served = lampfit.shares(existing)
    fixtures = defaultdict(list)
    chests = defaultdict(list)
    for district in range(1, 7):
        for prop in _read(f"rooms_dressing_D{district}")["rows"]:
            if prop["mesh"].removeprefix("SM_") in SOURCES and prop["owner"] in occupied:
                fixtures[prop["room"]].append(prop)
            if prop["mesh"] in LIDS and prop["owner"] in occupied:
                chests[prop["room"]].append(prop)

    meshes, rows = warehouse_lamps.placements()
    brackets, pools = passage_lamps.placements()
    meshes.extend(brackets)
    rows.extend(pools)
    for owner, lot in sorted(lots.items()):
        for room in shells.published()[owner]["rooms"]:
            rid = room["id"]
            if lampfit.outdoors(room) or room.get("openAir"):
                continue
            if rid not in served:
                if room["purpose"] == "sleep" and not fixtures[rid]:
                    fixtures[rid].extend(bedside(chest) for chest in chests[rid])
                for prop in fixtures[rid]:
                    if row := practical(prop, room, lot):
                        if prop.get("role") == "bedside":
                            meshes.append(prop)
                        rows.append(row)
                        break  # One pool even in the oil merchant's room of stock.
            # The lamp clock leaves these spaces without a source at noon.
            # Preserve the established open shop fronts and ceremonial halls.
            if rid not in served or room["purpose"] in ("sleep", "watch", "kitchen", "workshop", "store"):
                if row := window_light.choose(lot, room):
                    if bounce := window_light.reflected(lot, room, row):
                        rows.append(bounce)
                        row["lumens"] = round(row["lumens"] * .48, 2)
                    rows.append(dict(row, room=rid))
    return meshes, rows


def main():
    meshes, rows = compose()
    for name, items in (("rooms_lanterns", meshes), ("lights_interiors", rows)):
        frame.write_json(TABLES / f"{name}.json", {"schemaVersion": 1, "table": name, "rows": items})
    windows = sum(r["kind"] == "Window" for r in rows)
    print(f"{len(meshes)} fixtures, {len(rows)} pools including {windows} window lights")


if __name__ == "__main__":
    main()
