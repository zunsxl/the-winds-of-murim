"""In-city editor frames for the 310 permanent looks, including the original 24.

  python -B -m tools.shuangjin.residents.capture_looks --smoke
  python -B -m tools.shuangjin.residents.capture_looks --ids 1,26 --views figure --conditions noon --presets epic
  python -B -m tools.shuangjin.residents.capture_looks --conditions noon,night,rainnoon --dry-run
  python -B -m tools.shuangjin.residents.capture_looks --details
  python -B -m tools.shuangjin.residents.capture_looks --details --check
  python -B -m tools.shuangjin.residents.capture_looks --check

Defaults to every look, figures at noon and night, Epic and Low. Repeat to fill gaps.
--details pairs each original with its sampled variant in rain at both presets.
It also includes the disputed wear at 2 m and a matched full/light load view
at Epic noon for each optional item.
Saved/Residents/looks/<preset>/<lookId:03d>/<view>__<condition>.png has an adjacent .json.
The record's id is the standing model. lookId and look identify the requested catalogue
entry. game.resident holds the actor and material readbacks from that viewport frame.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from itertools import product
from pathlib import Path

import numpy as np

from tools.shuangjin.population import looks as outfits
from tools.shuangjin.residents import capture
from tools.shuangjin.residents.capture import city_capture

CATALOGUE = outfits.PAGE
COUNT = outfits.TOTAL
VIEWS = ("figure", "portrait", "back", "shoulder", "levels")
CONDITIONS = ("noon", "night", "rainnoon")

# Repeat the sixth study's faces and loads and the eighth study's porter.
# Replace the second black-haired host with the greying host, 36.
# The first three IDs are black, chestnut and greying. Last two are the
# full and lighter loads used for the matched rear and side views.
CLOSE_RECHECKS = {
    1: ((88, 35, 173), 88, 173),
    3: ((257, 165, 246), 165, 257),
    9: ((100, 71, 129), 100, 71),
    13: ((29, 41, 36), 41, 29),
    18: ((201, 197, 160), 160, 197),
}

# Compare the throat shadow on 173 with the original and with another
# porter at the same height and weathering under the same lamp.
PORTER_NIGHT = (1, 44)

# The player views left the inspector's case rub, the scribe's pale
# cloth, the host's sleeves and the instructor's elbows in doubt.
# Model to {look: finish}. Sun-fading is 2 and rubbing is 3.
WEAR_RECHECKS = {9: {148: 3}, 10: {66: 3}, 13: {114: 3, 222: 2}, 15: {132: 3, 296: 3}}

# Keep the shoulder comparisons above. For the new checks, tilt the same
# 2 m player lens down to include hips and sleeves or the host's dusty hem.
LOWER_WEAR = {2: {45: 2, 231: 3}, 4: {77: 2, 261: 3}, 13: {95: 1}, 16: {297: 3}, 24: {213: 3}}

# In the posed R2 mesh, in cm from the soles (forward, actor right, up). A positive
# azimuth places the camera on the actor's right. Elevation looks down when positive.
# Azimuth, elevation and distance are measured from the item, not the body axis.
# Use the same target even when the second look is taller or the item is missing.
LOAD_CAMERAS = {
    # model: (aim offset, azimuth degrees, elevation degrees, distance cm)
    2: ((15, -11, 92), -48, 0, 170),      # fid under the coil
    3: ((20, 13, 98), 65, 10, 162),       # pegs beside the apron
    4: ((-2, 1, 94), 160, 10, 170),       # sheath under the cape
    5: ((25, 5, 93), 30, 0, 170),         # net below the hands
    7: ((-11, 3, 114), -122, 0, 168),     # both paddles behind the bar
    9: ((1, -20, 114), -135, 10, 195),    # case and long shoulder strap
    10: ((18, -14, 100), -30, -7, 170),   # manifest below the sleeve
    12: ((10, 10, 105), 60, 20, 180),     # book and tally clear of the sleeve
    13: ((45, 2, 124), 75, 35, 185),      # service on the tray
    14: ((20, 8, 93), 60, 0, 175),        # tool pouch
    18: ((17, 16, 93), 65, -5, 175),      # loop and kit
    19: ((21, 17, 90), 55, 12, 175),      # belt roll
    22: ((10, -17, 101), -85, 10, 180),   # incense case
}


def catalogue():
    with CATALOGUE.open("rb") as stream:
        raw = stream.read(outfits.check.MAX_BYTES + 1)
    if len(raw) > outfits.check.MAX_BYTES:
        raise ValueError("Looks.json exceeds the game loader's 64 KiB limit")
    data = json.loads(raw)
    if (not isinstance(data, dict) or type(data.get("schemaVersion")) is not int or data["schemaVersion"] != 1
            or not isinstance(data.get("rows"), list) or len(data["rows"]) != COUNT):
        raise ValueError(f"expected schemaVersion 1 and {COUNT} looks")
    for i, look in enumerate(data["rows"], 1):
        outfits.check_row(look, i)
    return data["rows"], hashlib.sha256(raw).hexdigest()


def build_inputs():
    """Seal the entire catalogue and cast, including the assets shared by variants and uncommitted capture code."""
    # This checkout may be opened through a Windows junction. Hash paths relative to the same resolved root.
    modules = (capture, capture.city, city_capture, capture.solids, capture.importer)
    code = [Path(__file__).resolve(), *(Path(mod.__file__).resolve() for mod in modules),
            capture.HERE / "survey.py", capture.HERE / "bodies.json", capture.importer.GAME, capture.DATA]
    assets = [p for p in capture.ASSETS.rglob("*") if p.suffix.lower() in (".uasset", ".uexp", ".ubulk", ".uptnl")]
    return {**capture.build_inputs(), "catalogueSha256": city_capture.digest(CATALOGUE),
            "residentAssetsSha256": capture.seal(capture.hashed(assets)),
            "sourceSha256": city_capture.compiled.source_digest(capture.ROOT),
            "captureSha256": capture.seal(capture.hashed(code))}


def shot_list(cast, looks, presets, conditions, groups):
    """Keep one camera fixed while the same actor wears successive looks, for matched framing and short waits."""
    models = {look["model"] for look in looks}
    rows = [r for r in cast if r["id"] in models]
    if {r["id"] for r in rows} != models:
        raise ValueError("missing standing model in Residents.json")
    views = [view for group in groups for view in capture.GROUPS[group]]
    found = capture.cameras(rows, {capture.CAMERA_OF.get(v, v) for v in views})
    shots = []
    for preset in presets:
        for condition in conditions:
            for row in rows:
                for view in views:
                    cam = found[row["id"]][capture.CAMERA_OF.get(view, view)]
                    if "missing" in cam:
                        raise ValueError(f"{row['key']} {view}: no clear camera, {cam['missing']}")
                    for look in looks:
                        if look["model"] == row["id"]:
                            shots.append({"id": row["id"], "key": row["key"], "row": row, "look": look,
                                          "view": view, "condition": condition, "preset": preset, **cam})
    return shots


def samples(looks):
    """Every cut and hair tone, prioritising disputed details, then the span of skin and height.

    Use the same lighter load for the rear, weather and detail checks. Pair it
    with a fully loaded back. On models without removable gear use both heights.
    """
    for model in range(1, 25):
        variations = [r for r in looks[24:] if r["model"] == model]
        if model in CLOSE_RECHECKS:
            ids, full_id, light_id = CLOSE_RECHECKS[model]
            by_id = {r["id"]: r for r in variations}
            if any(i not in by_id or by_id[i]["hair"] != tone for tone, i in enumerate(ids, 1)):
                raise ValueError(f"check the close hair comparisons on model {model}")
            yield model, tuple(by_id[i] for i in ids), by_id[light_id], by_id[full_id]
            continue

        def score(group):
            def span(field):
                values = [r[field] for r in group]
                return max(values) - min(values)

            return span("carry"), span("weather"), span("height"), len({r["wear"] for r in group})

        heads = max(product(*[[r for r in variations if r["hair"] == hair] for hair in (1, 2, 3)]), key=score)
        light = max(heads, key=lambda r: (r["carry"], r["height"]))
        full = min(heads, key=lambda r: (r["carry"], r["height"], r is light))
        yield model, heads, light, full


def load_camera(row, others):
    """One matched player-lens view of the optional item. Fail closed if the place changes."""
    offset, side, elevation, distance = LOAD_CAMERAS[row["id"]]
    target = capture.turned([offset], row)[0]
    a, b = math.radians(row["yawDeg"] + side), math.radians(elevation)
    radial = np.array([math.cos(a), math.sin(a), 0.])
    across = np.array([-math.sin(a), math.cos(a), 0.])
    up = np.array([0., 0., 1.])
    eye = target + distance * (radial * math.cos(b) + up * math.sin(b))
    yaw, pitch = capture.aim(eye, target)
    if solid := capture.lens_in("load", eye, yaw, pitch):
        raise ValueError(f"{row['key']} load: lens in {solid}")
    # Probe the item and its surroundings, including the possible height change.
    vertical = up * math.cos(b) - radial * math.sin(b)
    # The document case's strap reaches from hip to shoulder.
    width, height = (30, 52) if row["id"] == 9 else (22, 25)
    for x, z in product((0, -width, width), (0, -height, height)):
        point = target + across * x + vertical * z
        wall = capture.others_in_front(eye, point, others) or capture.city.blocked(eye, point)
        if wall:
            raise ValueError(f"{row['key']} load: {wall} obstructs the item at {x}, {z} cm")
    return {"pose": [round(float(v), 2) for v in (*eye, yaw, pitch)], "sideDeg": side,
            "lens": "play", "farCm": distance}


def load_shots(cast, groups):
    """The same full and light looks as the back pair on each supported model."""
    if LOAD_CAMERAS.keys() != outfits.OPTIONAL_LOAD_MODELS:
        raise ValueError("load cameras do not match the supported models")
    standing = {r["id"]: r for r in cast}
    shots = []
    for model, _, light, full in groups:
        if model not in LOAD_CAMERAS:
            continue
        if full["carry"] != 0 or light["carry"] != 1:
            raise ValueError(f"model {model} needs both load states")
        row = standing[model]
        cam = load_camera(row, [r for r in cast if r["id"] != model])
        for look in (full, light):
            shots.append({"id": model, "key": row["key"], "row": row, "look": look, "view": "load",
                          "condition": "noon", "preset": "epic", **cam})
    return shots


def wear_rows(looks, comparisons, already_shown=()):
    selected = []
    for model, finishes in comparisons.items():
        for i, finish in finishes.items():
            row = looks[i - 1]
            if row["model"] != model or row["wear"] != finish or row in already_shown:
                raise ValueError(f"check the extra wear comparison for look {i}")
            selected.append(row)
    return selected


def wear_pose(row, others, shoulder):
    """Keep the shoulder eye. Check the new lens and sight lines down to the hem or lap."""
    eye = np.array(shoulder[:3])
    high, width, half_height = (44, 24, 26) if row["id"] == 13 else (100, 50, 42)
    points = [(0, x, high + z) for x, z in product((0, -width, width), (0, -half_height, half_height))]
    targets = capture.turned(points, row)
    yaw, pitch = (round(v, 2) for v in capture.aim(eye, targets[0]))
    if solid := capture.lens_in("wear", eye, yaw, pitch):
        raise ValueError(f"{row['key']} wear: lens in {solid}")
    for point in targets:
        wall = capture.others_in_front(eye, point, others) or capture.city.blocked(eye, point)
        if wall:
            raise ValueError(f"{row['key']} wear: {wall} obstructs the clothing")
    return [*shoulder[:3], yaw, pitch]


def detail_shots(cast, looks):
    """Additional evidence, one group per cut. Order by model so adjacent views share a camera setup."""
    groups = list(samples(looks))
    heads = [r for _, three, _, _ in groups for r in three]
    light = [r for _, _, r, _ in groups]
    porters = [looks[i - 1] for i in PORTER_NIGHT]
    if any(r["model"] != 1 for r in porters) or any(porters[1][k] != light[0][k] for k in ("height", "weather")):
        raise ValueError("check the porter's night portrait controls")
    wear = wear_rows(looks, WEAR_RECHECKS, heads)
    lower = wear_rows(looks, LOWER_WEAR)
    tilted = shot_list(cast, lower, ["epic"], ["noon"], ["shoulder"])
    for shot in tilted:
        others = [r for r in cast if r["id"] != shot["id"]]
        shot.update(view="wear", pose=wear_pose(shot["row"], others, shot["pose"]))
    backs = [r for _, _, light, full in groups for r in (light, full)]
    rain = [r for sample in light for r in (looks[sample["model"] - 1], sample)]
    shots = [*shot_list(cast, heads, ["epic"], ["noon"], ["portrait", "shoulder"]),
             *shot_list(cast, wear, ["epic"], ["noon"], ["shoulder"]),
             *tilted,
             *shot_list(cast, backs, ["epic"], ["noon"], ["back"]),
             *load_shots(cast, groups),
             *shot_list(cast, light, ["epic"], ["noon"], ["levels"]),
             *shot_list(cast, light, ["epic"], ["night"], ["portrait", "shoulder"]),
             *shot_list(cast, porters, ["epic"], ["night"], ["portrait"]),
             *shot_list(cast, rain, ["epic", "low"], ["rainnoon"], ["figure"])]
    return sorted(shots, key=lambda s: (s["preset"], s["condition"], s["lens"], s["id"]))


def launches(shots, limit=COUNT):
    """One editor start per preset, condition and lens for 310 figures. The hook renews sessions within that launch."""
    batches = {}
    for shot in shots:
        key = shot["preset"], shot["condition"], shot["lens"]
        batches.setdefault(key, []).append(shot)
    for (preset, condition, lens), some in batches.items():
        for start in range(0, len(some), limit):
            yield preset, condition, lens, some[start:start + limit]


def picture(shot):
    return capture.folder(shot) / f"{shot['view']}__{shot['condition']}.png"


def snapshot(cast, digest):
    if fault := city_capture.compiled.stale(capture.ROOT):
        raise ValueError(fault)
    seals = capture.people_seals(cast)
    if absent := [i for i, s in seals.items() if not s]:
        raise ValueError(f"not imported yet: {absent}")
    build = build_inputs()
    if build["catalogueSha256"] != digest or cast != capture.on_disk():
        raise ValueError("catalogue or cast changed while preparing cameras")
    return build, seals


def verified(shots, cast):
    """For packet assembly, return only the PNG paths whose requested looks and frame records are current."""
    looks, digest = catalogue()
    if any(shot["look"] != looks[shot["look"]["id"] - 1] for shot in shots):
        raise ValueError("shot list does not match the current catalogue")
    build, seals = snapshot(cast, digest)
    return {picture(s) for s, keep in zip(shots, capture.reusable(shots, build, seals, cast)) if keep}


def recheck_looks(path, looks):
    """Repeat every open comparison and include neighbours on the same cut, regardless of colour rank."""
    affected = {model for model, _, _ in outfits.disputed_pairs(path, looks)}
    if not affected:
        raise ValueError("no open comparisons to repeat")
    return [row for row in looks if row["model"] in affected]


def request(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--ids", help="comma-separated look IDs, 1 through 310")
    selection.add_argument("--recheck", type=Path, help="pair decision TSV, include all looks on disputed models")
    selection.add_argument("--smoke", action="store_true", help="one original and its first variant, Epic noon by default")
    selection.add_argument("--details", action="store_true", help="the complete supplementary inspection set")
    parser.add_argument("--presets", help="epic,low")
    parser.add_argument("--conditions", help=",".join(CONDITIONS))
    parser.add_argument("--views", default="figure", help=",".join(VIEWS))
    parser.add_argument("--per-launch", type=int, default=COUNT, help="maximum frames per editor start")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="plan all requested cameras and scripts without Unreal")
    mode.add_argument("--check", action="store_true", help="verify the requested cache without launching Unreal")
    args = parser.parse_args(argv)
    if not 1 <= args.per_launch <= COUNT:
        parser.error(f"--per-launch must be 1 to {COUNT}")

    def names(value, known, label):
        return list(dict.fromkeys(capture.names(value, known, parser, label)))

    presets = names(args.presets if args.presets is not None else ("epic" if args.smoke else "epic,low"),
                    city_capture.PRESETS, "presets")
    conditions = names(args.conditions if args.conditions is not None else ("noon" if args.smoke else "noon,night"),
                       CONDITIONS, "conditions")
    views = names(args.views, VIEWS, "views")
    looks, digest = catalogue()
    if args.smoke:
        variant = looks[24]
        looks = [looks[variant["model"] - 1], variant]
    elif args.ids is not None:
        ids = names(args.ids, [str(row["id"]) for row in looks], "look IDs")
        looks = [row for row in looks if str(row["id"]) in ids]
    elif args.recheck is not None:
        try:
            looks = recheck_looks(args.recheck, looks)
        except (OSError, ValueError, csv.Error) as error:
            parser.error(str(error))
    cast = capture.on_disk()
    if args.details and (args.presets is not None or args.conditions is not None or args.views != "figure"):
        parser.error("--details selects its own presets, conditions and views")
    shots = detail_shots(cast, looks) if args.details else shot_list(cast, looks, presets, conditions, views)
    return args, cast, digest, shots


def main(argv=None):
    args, cast, digest, shots = request(argv)
    if args.dry_run:
        for preset, condition, lens, some in launches(shots, args.per_launch):
            parts = capture.split(some, preset, capture.look_label(some[0], "0" * 32))
            sessions = sum(s["op"] == "start_session" for script, _ in parts for s in script["steps"])
            print(f"{preset} {condition} {lens}: frames={len(some)} scripts={len(parts)} sessions={sessions}")
        return 0
    build, seals = snapshot(cast, digest)
    todo = [s for s, keep in zip(shots, capture.reusable(shots, build, seals, cast)) if not keep]
    print(f"{len(shots) - len(todo)} of {len(shots)} frames verified in {capture.LOOK_OUT}", flush=True)
    if args.check:
        for s in todo:
            print(f"missing or stale: {picture(s)}")
        return int(bool(todo))
    failed = 0
    for preset, condition, lens, some in launches(todo, args.per_launch):
        print(f"{condition}: {len(some)} frames", flush=True)
        passed = capture.run(preset, lens, some, build, seals, cast, read_build=build_inputs)
        failed += len(some) - passed
        if not passed:
            break
    return int(bool(failed))


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from error
