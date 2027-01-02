"""Measure walkable support in the assembled city with the editor, including its streamed detail.

    python -B -m tools.shuangjin.navigation.survey

The plan limits the search in XY and supplies seeds on each level. Only the map decides what a
resident can stand on. The intermediate mask and height samples are local building aids.
"""
from __future__ import annotations

import json
import math

from tools.shuangjin.common.frame import ROOT, STAGE, load_city, lot_to_plan, plan, ue, write_json

WORK = ROOT / "Saved/Crossings/Navigation"
PITCH = 10  # cm, less than half a going on the tightest staircase
SIZE = 2 * (54000 // PITCH)  # include the last bend of Goldrice road


def rooms():
    for source in ("houses", "landmarks"):
        table = STAGE / "Placements" / f"rooms_{source}.json"
        yield from json.loads(table.read_text(encoding="utf-8"))["lots"]


def doors():
    for source in ("houses", "landmarks"):
        table = STAGE / "Placements" / f"doors_{source}.json"
        yield from json.loads(table.read_text(encoding="utf-8"))["rows"]


def residents():
    return json.loads((ROOT / "Content/Data/Residents.json").read_text(encoding="utf-8"))["residents"]


def outdoor_sites():
    """Static positions only. Indoor destinations already use the room IDs."""
    folder = ROOT / "Content/Data/Population"
    for table, prefix in (("Workplaces", "post"), ("Haunts", "public")):
        for row in json.loads((folder / f"{table}.json").read_bytes())["rows"]:
            if not row["lot"]:
                yield f"{prefix}/{row['id']}", row["atCm"]


def prepare():
    from PIL import Image, ImageDraw
    from tools.shuangjin.survey.geom import door_point, lot_rect
    from tools.shuangjin.engine.traversal import haul

    city = load_city()
    lots = {lot["id"]: lot for lot in city["lots"]}
    mask = Image.new("L", (SIZE, SIZE))
    draw = ImageDraw.Draw(mask)
    seeds = []

    def cell(x, y, *_):
        return round(x / PITCH) + SIZE // 2, round(y / PITCH) + SIZE // 2

    def run(points, width):
        pixels = [cell(*ue(*p)) for p in points]
        margin = round(50 * width / PITCH)
        draw.line(pixels, fill=1, width=2 * margin + 1)
        for x, y in pixels:
            draw.ellipse((x - margin, y - margin, x + margin, y + margin), fill=1)
        seeds.extend(ue(*p) for p in points if len(p) == 3)

    for street in city["streets"]:
        run(street["points"], street["width"] + 4)
    for bridge in city["crossings"]:
        run(bridge["deck"], bridge["width"])
    for pier in city["piers"]:
        run(pier["line"], pier["width"])
        a, b = pier["line"][:2]
        length = math.dist(a[:2], b[:2])
        inland = [a[i] + 10 * (a[i] - b[i]) / length for i in range(2)]
        run([inland, a], pier["width"] + 3)
    run([haul(-1), haul(11)], 5)
    run([haul(-44)[:2], haul(-1)], 5)
    for court in city["courts"]:
        x, y, w, d = (court[k] for k in ("e", "s", "w", "d"))
        draw.rectangle((cell(*ue(x - 1, y - 1)), cell(*ue(x + w + 1, y + d + 1))), fill=1)
        seeds.append(ue(x + w / 2, y + d / 2, court["h"]))
    for lot in lots.values():
        outline = lot_rect(lot, [max(2.5, m) for m in lot["pad"]["margin"]])
        draw.polygon([cell(*ue(*p)) for p in outline], fill=1)
        run([door_point(lot), lot["approach"]["to"]], 5)
    # The timber landing on the D1 quay lies beyond the street survey. Extend the
    # search to the nearest street. Only connected, supported floor can form a walk.
    corners = [p for street in city["streets"] for p in street["points"]]
    for _, at in outdoor_sites():
        if not mask.getpixel(cell(*at)):
            spot = plan(*at)
            corner = min(corners, key=lambda p: math.dist(p, spot))
            # Leave room to go around the stacks of cargo between the quay and the street.
            run([spot, corner], max(4, math.dist(spot, corner)))
    for block in rooms():
        lot = lots[block["lot"]]
        for room in block["rooms"]:
            x, y, u, v = room["rect"]
            for i in (.25, .5, .75):
                for j in (.25, .5, .75):
                    seeds.append(ue(*lot_to_plan(lot, x + i * (u - x), y + j * (v - y)),
                                    block["floor"] + room["floor"]))
    seeds.extend(row["at"] for row in doors())
    for resident in residents():
        x, y, z = resident["feetCm"]
        a, b = cell(x, y)
        draw.ellipse((a - 40, b - 40, a + 40, b + 40), fill=1)
        seeds.append((x, y, z))
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "mask.bin").write_bytes(mask.tobytes())
    write_json(WORK / "seeds.json", seeds)


def main():
    """Called by the shared Unreal session script, using only the editor's Python libraries."""
    import unreal
    from ue_util import MAP, ensure_sublevels_loaded, log
    if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(MAP):
        raise RuntimeError(f"Cannot open {MAP}")
    ensure_sublevels_loaded()
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    seeds = json.loads((WORK / "seeds.json").read_text(encoding="utf-8"))
    if not unreal.MurimCityAssemblyLibrary.survey_footpaths(world, PITCH, [unreal.Vector(*p) for p in seeds]):
        raise RuntimeError("No walkable support found")
    log("Footpath survey complete")


def measure():
    from tools.shuangjin.engine.run import TEMPLATE, launch
    prepare()
    session = ROOT / "tools/shuangjin/engine/session.py"
    return launch([TEMPLATE, f"-ExecutePythonScript={session.as_posix()}", "-unattended", "-nop4", "-nosplash",
                   "-nosound", "-nullrhi", "-stdout", "-FullStdOutLogOutput"], "footpaths.log",
                  {"SJX_STEPS": "tools.shuangjin.navigation.survey", "PYTHONDONTWRITEBYTECODE": "1"},
                  success="[SJX] Footpath survey complete")


if __name__ == "__main__":
    raise SystemExit(measure())
