"""In-city editor frames for the 310 permanent looks, including the original 24.

  python -B -m tools.shuangjin.residents.capture_looks --smoke
  python -B -m tools.shuangjin.residents.capture_looks --ids 1,26 --views figure --conditions noon --presets epic
  python -B -m tools.shuangjin.residents.capture_looks --conditions noon,night,rainnoon --dry-run
  python -B -m tools.shuangjin.residents.capture_looks --details
  python -B -m tools.shuangjin.residents.capture_looks --check

Defaults to every look, figures at noon and night, Epic and Low. Repeat to fill gaps.
Saved/Residents/looks/<preset>/<lookId:03d>/<view>__<condition>.png has an adjacent .json.
The record's id is the standing model. lookId and look identify the requested catalogue
entry. game.resident holds the actor and material readbacks from that viewport frame.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from itertools import product
from pathlib import Path

from tools.shuangjin.population import looks as outfits
from tools.shuangjin.residents import capture
from tools.shuangjin.residents.capture import city_capture

CATALOGUE = outfits.PAGE
COUNT = outfits.TOTAL
VIEWS = ("figure", "portrait", "back", "shoulder", "levels")
CONDITIONS = ("noon", "night", "rainnoon")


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
    """Every cut, all three hair tones and the widest span of skin and height available together.

    Use the same lighter load for the rear, weather and detail checks. Pair it
    with a fully loaded back. On models without removable gear use both heights.
    """
    for model in range(1, 25):
        variations = [r for r in looks[24:] if r["model"] == model]

        def score(group):
            def span(field):
                values = [r[field] for r in group]
                return max(values) - min(values)

            return span("carry"), span("weather"), span("height"), len({r["wear"] for r in group})

        heads = max(product(*[[r for r in variations if r["hair"] == hair] for hair in (1, 2, 3)]), key=score)
        light = max(heads, key=lambda r: (r["carry"], r["height"]))
        full = min(heads, key=lambda r: (r["carry"], r["height"], r is light))
        yield model, heads, light, full


def detail_shots(cast, looks):
    """Additional evidence, one group per cut. Order by model so adjacent views share a camera setup."""
    groups = list(samples(looks))
    heads = [r for _, three, _, _ in groups for r in three]
    backs = [r for _, _, light, full in groups for r in (light, full)]
    light = [r for _, _, r, _ in groups]
    shots = [*shot_list(cast, heads, ["epic"], ["noon"], ["portrait", "shoulder"]),
             *shot_list(cast, backs, ["epic"], ["noon"], ["back"]),
             *shot_list(cast, light, ["epic"], ["noon"], ["levels"]),
             *shot_list(cast, light, ["epic"], ["night"], ["portrait", "shoulder"]),
             *shot_list(cast, light, ["epic", "low"], ["rainnoon"], ["figure"])]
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


def request(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--ids", help="comma-separated look IDs, 1 through 310")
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
