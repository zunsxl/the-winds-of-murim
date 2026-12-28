"""Measure contrast retention using the in-engine linear matte-card probe.

  python tools/shuangjin/engine/air_pass.py --dry-run
  python tools/shuangjin/engine/air_pass.py --preset both --condition rain
  python tools/shuangjin/engine/air_pass.py --preset low --condition noon

Each preset/condition gets two fresh game processes. The probe compares air
off/on twice in the same frozen frame with and without local fog pockets.
Its origin at plan (-34 m, 330 m) lies inside the Estuary fog pocket.
The 256x256 scene capture is an instrument. Review the native walks separately
for parallax, transitions, foreground action and the unlit signal at 253 m.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import uuid
from pathlib import Path
from statistics import fmean

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture  # noqa: E402
from run import LOGS  # noqa: E402
from tools.shuangjin.engine import audit_evidence as audit  # noqa: E402

DISTANCES = (6, 35, 100, 253)
SEED = 20260101
CONDITIONS = ("rain", "noon")
RESETS = (1, 2)
MIN_REFERENCE = 1e-4  # Same floor as measure_air for a resolved linear luminance difference.
ERRORS = (OSError, ValueError, OverflowError, TypeError, KeyError)


def script(preset, condition, stem):
    plan = capture.script(stem, [], [], preset)
    plan["kind"] = "Measure"
    plan["evidence"] = [stem + ".json"]
    clock, weather = capture.steps_for([], condition, preset)
    # Let the live world settle, then return to the exact clock tick and freeze it.
    plan["steps"][-1:-1] = [
        clock, weather, {"op": "wait_frames", "frames": capture.FIRST_SETTLE_FRAMES}, {"op": "wait_ready"},
        dict(clock, flag=True), weather, {"op": "wait_frames", "frames": capture.SETTLE_FRAMES},
        {"op": "measure_air", "output": stem + ".json"},
    ]
    return plan


def read_probe(game, stem, preset, condition):
    """Reject incomplete, mismatched or unresolved pairs before summarizing any ratios."""
    audit.match(game, {"schemaVersion": 1, "checkId": stem, "runId": stem, "seed": str(SEED),
                       "effectivePreset": audit.NATIVE[preset][0], "scalabilityLevel": 3 if preset == "epic" else 0,
                       "captureSource": "SCS_SceneColorSceneDepth", "resolution": [256, 256],
                       "cameraCm": [-25900, 5500, 160], "samplePixels": [16, 8]})
    for field, expected in (("preExposure", 1), ("yawDeg", 0), ("pitchDeg", 0), ("fovDeg", 8), ("cardPixels", 64),
                            ("cardKeyLux", 4), ("cardLightChannel", 2)):
        audit.number(game, field, expected, expected)
    for field in ("frameId", "pocketCount"):
        audit.require(type(game[field]) is int and game[field] >= 1, f"invalid {field}")
    hour, season, day, state = capture.CONDITIONS[condition]
    audit.match(game["clock"], {"year": 1, "season": season, "day": day, "paused": True,
                                "tickInDay": round(hour * capture.TICKS_PER_HOUR)})
    sky = game["weather"]
    audit.match(sky, {key: audit.WEATHER[state] for key in ("state", "currentState", "targetState")})
    rain = int(state == capture.RAIN)
    for field, expected in (("blendAlpha", 1), ("rain", rain), ("snow", 0)):
        audit.number(sky, field, expected, expected)

    required = {(p, d, r) for p in (False, True) for d in DISTANCES for r in (0, 1)}
    samples = []
    audit.require(isinstance(game["rows"], list), "missing probe rows")
    for row in game["rows"]:
        pockets, distance, repeat = row["pockets"], row["distanceM"], row["repeat"]
        key = (pockets, distance, repeat)
        audit.require(type(pockets) is bool and type(distance) is int and type(repeat) is int
                      and key in required, f"duplicate or unexpected probe {key}")
        required.remove(key)
        depth = 100 * distance
        tolerance = max(1, depth * .002)
        delta = {}
        for layer in ("off", "on"):
            pair = row[layer]
            for field in ("darkDepthCm", "lightDepthCm"):
                audit.number(pair, field, depth - tolerance, depth + tolerance)
            delta[layer] = audit.number(pair, "light", 0) - audit.number(pair, "dark", 0)
        audit.require(delta["off"] > MIN_REFERENCE, f"unresolved air-off pair {key}")
        ratio = delta["on"] / delta["off"]
        audit.check(math.isclose(ratio, audit.number(row, "ratio"), abs_tol=1e-6, rel_tol=1e-5),
                    f"engine ratio disagrees with linear readings at {key}")
        samples.append(dict(pockets=pockets, distanceM=distance, repeat=repeat, deltaOff=delta["off"],
                            deltaOn=delta["on"], retention=ratio))
    audit.require(not required, f"missing probe rows {sorted(required)}")
    return samples


def summarize(takes, condition):
    """Report measured ranges across both resets and both within-frame repeats."""
    audit.require(len(takes) == len(RESETS) == len({t["runId"] for t in takes}), "need independent resets")
    audit.require(len({t["pocketCount"] for t in takes}) == 1, "pocket count changed between resets")
    profiles = []
    for pockets in (True, False):
        ranges = []
        for distance in DISTANCES:
            group = [s for t in takes for s in t["samples"] if s["pockets"] == pockets and s["distanceM"] == distance]
            ratios = [s["retention"] for s in group]
            ranges.append(dict(distanceM=distance, minimum=min(ratios), maximum=max(ratios), mean=fmean(ratios),
                               spread=max(ratios) - min(ratios), meanDeltaOff=fmean(s["deltaOff"] for s in group),
                               meanDeltaOn=fmean(s["deltaOn"] for s in group)))
        # A positive gap means even the lowest nearer reading exceeds the highest farther one.
        gaps = [a["minimum"] - b["maximum"] for a, b in zip(ranges[1:], ranges[2:])]
        profiles.append(dict(pockets=pockets, readings=ranges, gap35To100=gaps[0], gap100To253=gaps[1],
                             decreasingBeyondObservedVariation=min(gaps) > 0,
                             nearBelowProvisional90=ranges[0]["minimum"] < .90 if condition == "rain" else None))
    return profiles


def measure(folder, stem, preset, condition, build):
    plan = script(preset, condition, stem)
    width, height = plan["resolution"]
    path = folder / (stem + ".script.json")
    raw = capture.HOOK_OUT / plan["evidence"][0]
    audit.require(not raw.exists(), f"pre-existing probe file {raw}")
    capture.write(path, plan)
    args = [capture.MAP, "-game", f"-PlaytestScript={path.relative_to(capture.ROOT).as_posix()}",
            f"-PlaytestRunId={stem}", f"-ForceSeed={SEED}", f"-MurimPlaytestIni=Saved/Playtest/{stem}.ini",
            "-RenderOffscreen", "-MurimNoCursorWarp", "-Windowed", f"-ResX={width}", f"-ResY={height}", "-ForceRes",
            "-nosound", "-nosplash", "-unattended", "-usefixedtimestep", "-fps=30", "-Deterministic", "-devlog",
            "-stdout", "-FullStdOutLogOutput"]
    log = LOGS / (stem + ".log")
    session = folder / (stem + ".session.json")
    capture.write(session, dict(runId=stem, arguments=args, scriptSha256=capture.digest(path), build=build))
    code = capture.launch(args, log.name, {}, success="Playtest script finished: PASS")
    audit.require(code == 0, f"engine failed for {stem}, see {log}")
    text = log.read_text(encoding="utf-8", errors="replace")
    audit.require("Playtest script finished: FAIL" not in text and f"Load map complete {capture.MAP}" in text,
                  f"wrong map or failed assertion for {stem}")
    probe = raw.rename(folder / raw.name)
    audit.require(build == capture.build_facts(), "build changed during measurements")
    game = audit.read_json(probe.read_bytes())
    samples = read_probe(game, stem, preset, condition)
    return dict(runId=stem, file=probe.name, sha256=capture.digest(probe), sessionSha256=capture.digest(session),
                frameId=game["frameId"], clock=game["clock"], weather=game["weather"],
                pocketCount=game["pocketCount"], samples=samples)


def run(presets, conditions, diagnostic=False):
    audit.require(capture.map_is_inspected(), "map inspection missing or stale")
    build = capture.build_facts()
    audit.require(all(build.get(k) for k in audit.BUILD_KEYS), "missing build provenance")
    evidence = capture.evidence(build, diagnostic)
    folder = capture.SHOTS / "air" / ("XA-" + uuid.uuid4().hex[:12])
    folder.mkdir(parents=True)
    print(folder.relative_to(capture.ROOT), flush=True)
    report = dict(schemaVersion=1, build=build, evidence=evidence, seed=str(SEED), groups=[], artVerdict=None,
                  instrument="256x256 Estuary capture, 4 lux card light on channel 2, forced weather and frozen clock",
                  measurement="Pre-tonemap linear Rec.709 Y, (light - dark) with view Fog on / Fog off, sky held",
                  review="Investigate flat ranges, abrupt jumps or near loss. Check the unlit 253 m signal on the walk.")
    try:
        for preset in presets:
            for condition in conditions:
                group = dict(preset=preset, condition=condition, takes=[])
                report["groups"].append(group)
                for reset in RESETS:
                    stem = f"{folder.name}-{preset}-{condition}-{reset}"
                    group["takes"].append(measure(folder, stem, preset, condition, build))
                group["profiles"] = summarize(group["takes"], condition)
                for profile in group["profiles"]:
                    readings = "  ".join(f"{r['distanceM']}m {r['mean']:.5f} [{r['minimum']:.5f},{r['maximum']:.5f}]"
                                         for r in profile["readings"])
                    print(f"{preset} {condition} pockets={profile['pockets']}  {readings}", flush=True)
        report["status"] = "DIAGNOSTIC" if diagnostic else "MEASURED"
    except ERRORS as error:
        report.update(status="BLOCKED", reason=str(error))
        raise
    finally:
        with (folder / "report.json").open("x", encoding="utf-8") as out:
            json.dump(report, out, indent=1, allow_nan=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--preset", choices=[*audit.NATIVE, "both"], default="both")
    parser.add_argument("--condition", choices=[*CONDITIONS, "both"], default="rain")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--diagnostic", action="store_true",
                        help="allow an uncommitted build, for trials. The report says that it is no release evidence")
    args = parser.parse_args(argv)
    presets = tuple(audit.NATIVE) if args.preset == "both" else (args.preset,)
    conditions = CONDITIONS if args.condition == "both" else (args.condition,)
    if args.dry_run:
        for preset in presets:
            for condition in conditions:
                plan = script(preset, condition, "preview")
                print(f"{preset} {condition} {plan['resolution']}  2 resets, 2 repeats, pockets on/off, {DISTANCES} m")
        return 0
    try:
        run(presets, conditions, args.diagnostic)
    except ERRORS as error:
        print(f"Air pass incomplete: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
