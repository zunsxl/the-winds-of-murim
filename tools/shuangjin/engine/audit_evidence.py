"""Check DEC-167 still evidence independently of the capture process. No engine launch.

  python tools/shuangjin/engine/audit_evidence.py --output Saved/Crossings/stills.json
  python tools/shuangjin/engine/audit_evidence.py --views SJ-05 --conditions noon,rain,rainnoon,rain-nostreaks
  python tools/shuangjin/engine/audit_evidence.py --views SJ-04-shadow --conditions noon-staff0,noon-staff10,noon-staff100 --fixed-ev 0

Defaults to all PT-31 through PT-34 review stops on Epic and Low. Use --views all
to include the additional control cameras. The source contains one folder per
preset. For packaged runs, supply an independent build manifest with the actual
game executable hash and select the capture method. Reports belong outside the
anonymous packet. READY means ready for still review only. No motion, independent
art verdict, district acceptance or playable Stage C is inferred from a PNG.
Without --build-manifest the editor modules must be compiled from the source on disk.
A frame from a working tree with uncommitted changes reads DIAGNOSTIC, never READY,
because no commit contains its build. The run then exits 2 unless --diagnostic is
given, which accepts such frames for trials and labels the whole report.
Pass the same --fixed-ev and --neutral options as capture.py for diagnostic
folders. These frames and layer controls remain separate from normal views.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture  # noqa: E402
from compiled import stale  # noqa: E402
from presets import OCCLUSION_KEYS, wrong_settings  # noqa: E402

METHODS = {"editor-offscreen": ("", "offscreenViewport"), "packaged-offscreen": ("packaged-", "offscreenViewport"),
           "packaged-viewport": ("packaged-viewport-", "playerViewport")}
# Keep the contract independent of the generator. A smaller diagnostic render cannot stand in for DEC-161.
NATIVE = {"epic": ("Epic", 2560, 1440), "low": ("Low", 1920, 1080)}
WEATHER = ("Clear", "OvercastMist", "Rain", "Snow")
BUILD_KEYS = ("commit", "mapSha256", "atmosphereSha256", "gameModuleSha256", "cityInputsSha256")
LAMP_CONTROLS = {"noemission", "nolamps", "lampson", "nobloom"}
LAMP_FIELDS = ("lampEmissionWeight", "lampSpillWeight", "hallLampIntensity", "hallLampVisible")
HALL_INTENSITY = 260 * .24  # D4-02, 260 lumens at assembly's city-wide LAMP_SCALE.


class Mismatch(ValueError):
    """An observed capture violates a registered check. Missing proof is handled separately."""


def require(valid, reason):
    if not valid:
        raise ValueError(reason)


def check(matches, reason):
    if not matches:
        raise Mismatch(reason)


def read_json(blob):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "duplicate JSON key")
        return obj

    def reject_constant(token):
        raise ValueError(f"invalid JSON constant {token}")

    data = json.loads(blob.decode("utf-8-sig"), object_pairs_hook=unique, parse_constant=reject_constant)
    require(isinstance(data, dict), "expected JSON object")
    return data


def number(data, key, low=-math.inf, high=math.inf):
    value = data[key]
    require(type(value) in (float, int) and math.isfinite(value) and low <= value <= high, f"invalid {key}")
    return value


def match(data, expected):
    for key, value in expected.items():
        require(type(data[key]) is type(value), f"invalid {key}")
        check(data[key] == value, f"unexpected {key}")


def check_pose(game, view):
    eye, actor = game["cameraPose"], game["actorPose"]
    require(actor["kind"] == "ghostCamera" and game["shoulderDistanceCm"] is None, "expected inspection camera")
    for key in ("xCm", "yCm", "zCm", "yawDeg", "pitchDeg", "rollDeg"):
        number(actor, key)
    x, y, z, yaw, pitch = capture.pose(view)
    for key, expected in (("eyeXCm", x), ("eyeYCm", y), ("eyeZCm", z), ("eyePitchDeg", pitch),
                          ("eyeRollDeg", 0), ("fovDeg", 75)):
        check(abs(number(eye, key) - expected) < 0.01, f"wrong {key}")
    check(abs(math.remainder(number(eye, "eyeYawDeg") - yaw, 360)) < 0.01, "wrong eyeYawDeg")
    check(number(game, "nearPlaneHitDistanceCm") >= 35, "near plane blocked")


def check_doors(game, view):
    """Open-door views carry the proof in the frame's own record. Frames taken before that record are not evidence."""
    require(isinstance(game["openDoors"], list), "invalid openDoors")
    try:
        capture.check_doors(game, view, required=True)
    except ValueError as error:
        raise Mismatch(str(error)) from error


def check_sky(game, weather, control):
    """Check the same forced weather source for stills and inspection walks."""
    sky = game["weather"]
    # The displayed state lags a change. The current and the coming state must both be the one that was asked for.
    match(sky, {key: WEATHER[weather] for key in ("state", "currentState", "targetState")})
    for key in ("rain", "snow", "mist", "blendAlpha", "windStrength", "windGustStrength", "morningMistWeight"):
        number(sky, key, 0, 1)
    for key in ("windX", "windY", "windTime", "blendTicks", "holdTicksRemaining"):
        number(sky, key)
    history = game["weatherHistory"]
    require(isinstance(history, list) and history and game["weatherHistoryTruncated"] is False,
            "incomplete weather history")
    previous = -1
    for event in history:
        frame = number(event, "frameId", 0, game["frameId"])
        number(event, "tickInDay", 0, 24 * capture.TICKS_PER_HOUR - 1)
        for key in ("simWetness", "simPuddle"):
            number(event, key, 0, 1)
        require(frame >= previous and event["currentState"] in WEATHER and event["targetState"] in WEATHER
                and type(event["forcedWeather"]) is bool, "invalid weather history")
        previous = frame
    last = history[-1]
    require(last["currentState"] == sky["currentState"] and last["targetState"] == sky["targetState"]
            and last["forcedWeather"], "weather history disagrees with shot")
    check(sky["blendAlpha"] == 1 and sky["rain"] == int(weather == capture.RAIN)
          and sky["snow"] == int(weather == capture.SNOW), "wrong precipitation or unsettled weather")
    if weather in (capture.RAIN, capture.SNOW):
        match(game["overrides"], {"rainHidden" if weather == capture.RAIN else "snowHidden": control == "nostreaks"})


def check_lamps(game, control):
    """Measure the material and light paths independently of the natural day/night schedule."""
    flags = game["overrides"]
    scheduled = number(game, "lampWeight", 0, 1)
    reference = 1 if control == "lampson" else scheduled
    emission = 0 if control == "noemission" else reference
    spill = 0 if control == "nolamps" else reference
    check(abs(number(flags, "lampEmissionWeight", 0, 1) - emission) <= .0001, "wrong lamp emission")
    # UpdateUrbanAndLowTierLighting caches intensity until the schedule moves by 0.005.
    lit = spill > .005
    applied = number(flags, "lampSpillWeight", 0, 1)
    check((applied > .005) == lit and abs(applied - spill) <= (.0051 if spill else .0001), "wrong lamp spill")
    match(flags, {"hallLampVisible": lit})
    intensity = number(flags, "hallLampIntensity", 0)
    expected = HALL_INTENSITY * spill if lit else 0
    check(abs(intensity - expected) <= (.32 if lit else .001), "wrong hall lamp intensity")


def check_light(game, control, forced=True, *, extra=()):
    # Mirror ComputeUrbanLightWeight. The dawn fade lasts 90 minutes, the evening rise lasts 60.
    hour = number(game["clock"], "tickInDay", 0, 24 * capture.TICKS_PER_HOUR - 1) / capture.TICKS_PER_HOUR
    t = min(1, max(0, (6.75 - hour) / 1.5, hour - 18))
    check(abs(number(game, "lampWeight", 0, 1) - t * t * (3 - 2 * t)) < .01, "wrong lamp schedule")
    for key in ("wetness", "puddle"):
        number(game, key, 0, 1)
    for key in ("sunSim", "sunRendered"):
        angle = number(game, key + "Deg", -90, 90)
        vector = game[key + "Direction"]
        require(isinstance(vector, list) and len(vector) == 3
                and all(type(v) in (int, float) for v in vector)
                and abs(math.hypot(*vector) - 1) < 0.001, f"invalid {key}Direction")
        require(abs(vector[2] - math.sin(math.radians(angle))) < .001, f"inconsistent {key} elevation")
    number(game, "sunLux", 0)
    ev = number(game, "ev100")
    adaptation = game["adaptation"]
    require(type(adaptation["enabled"]) is bool, "invalid adaptation state")
    for key in ("method", "minBrightness", "maxBrightness", "bias"):
        number(adaptation, key)
    exposure = number(adaptation, "exposure", 0) * number(adaptation, "luminanceMax", 0)
    require(exposure > 0 and abs(ev + math.log2(exposure)) < .001, "inconsistent EV100")
    flags = game["overrides"]
    if "bloom" in flags or control == "nobloom":
        match(flags, {"bloom": control != "nobloom"})
    match(flags, {"forcedWeather": forced, "fog": control != "nohaze", "scaleFigure": control == "figure",
                  "pointLights": True, "spotLights": True,
                  "directionalLights": control != "nosun", "engineMessages": False})
    if control in LAMP_CONTROLS or any(key in flags for key in LAMP_FIELDS):
        check_lamps(game, control)
    if control not in capture.STAFF_LIFTS:
        require("staffLiftCm" not in flags and "staffBaseZCm" not in flags, "unexpected shadow staff")
    return check_rendered_family(game, control, extra)


def check_rendered_family(game, control, extra):
    """Verify the rendered family, not just the command line or the exposure settings of a probe view."""
    diagnostics = game.get("diagnostics")
    # A script containing a fog step also records the restored adaptive state on subsequent frames.
    if extra or control == "nohaze" or "diagnostics" in game:
        require(isinstance(diagnostics, dict), "missing diagnostic view evidence")
        fixed = bool(extra) and extra[0].startswith("-MurimFixedEV=")
        neutral = "-MurimNeutral" in extra
        match(diagnostics, {"appliedFrameId": game["frameId"], "fixedApplied": fixed, "neutralRequested": neutral,
                            "neutralApplied": neutral, "mistHidden": control == "nohaze"})
        if fixed:
            target = float(extra[0].split("=")[1])
            check(abs(number(diagnostics, "fixedEV100") - target) <= .0001, "wrong fixed EV100")
            check(abs(number(game, "ev100") - target) <= .02, "measured exposure missed fixed EV100")
        else:
            require(diagnostics["fixedEV100"] is None, "unexpected fixed EV100")
        return {key: diagnostics[key] for key in ("appliedFrameId", "fixedApplied", "fixedEV100", "neutralRequested",
                                                  "neutralApplied", "mistHidden")}
    return None


def record_controls(game, row, extra):
    flags, control = game["overrides"], row["control"]
    require(type(flags["bloom"]) is bool, "invalid bloom state")
    row["bloom"] = flags["bloom"]
    require(type(flags["hallLampVisible"]) is bool, "invalid hall lamp visibility")
    row["hallLampVisible"] = flags["hallLampVisible"]
    for key in ("lampEmissionWeight", "lampSpillWeight", "hallLampIntensity"):
        row[key] = number(flags, key)
    family = check_light(game, control, extra=extra)
    if family is not None:
        row["diagnostics"] = family
        if family["fixedApplied"]:
            require(type(game["clock"]["paused"]) is bool, "invalid paused state")
            row["clockPaused"] = game["clock"]["paused"]
            row["sky"] = {k: game[k] for k in ("sunSimDirection", "sunRenderedDirection", "sunLux")}
            row["sky"].update({k: game["weather"][k] for k in ("rain", "snow", "mist", "morningMistWeight")})
    if control in capture.STAFF_LIFTS:
        lift = number(flags, "staffLiftCm")
        base = number(flags, "staffBaseZCm")
        row.update(staffLiftCm=lift, staffBaseZCm=base, receiverZCm=base - lift)
        check(row["view"] == "SJ-04-shadow" and lift == capture.STAFF_LIFTS[control], "wrong staff trial")
        check(980 <= base - lift <= 1020, "staff ground outside receiver trace")


def check_metadata(data, row, build, method, extra):
    view, preset, condition = row["view"], row["preset"], row["condition"]
    base, _, control = condition.partition("-")
    label, width, height = NATIVE[preset]
    prefix, capture_method = METHODS[method]
    packaged = bool(prefix)
    require(data["sha256"] == row["sha256"], "PNG hash mismatch")
    require(type(data["build"]["dirty"]) is bool, "unknown working tree state")
    for key in build:
        require(data["build"][key] == build[key], f"wrong build {key}")
    require(data["build"].get("packaged", False) is packaged, "wrong build type")
    require(data["file"] == Path(row["file"]).name and data["view"] == view and data["condition"] == base
            and data["control"] == (control or None), "wrong sidecar identity")
    game = data["game"]
    require(game["filename"] == capture.shot_name(view, condition, preset), "wrong engine filename")
    require(isinstance(game["runId"], str) and game["runId"].strip(), "missing run identity")
    require(isinstance(game["checkId"], str) and game["checkId"].strip(), "missing script identity")
    if packaged:
        require(game["checkId"] == f"XC-packaged-{condition}", "wrong packaged script")
    require(type(game["frameId"]) is int and game["frameId"] >= 0, "invalid frameId")
    require(game["packaged"] is packaged and game["captureMethod"] == capture_method, "wrong capture method")
    require(data["exec"] == extra, "unregistered or mismatched diagnostic arguments")
    for key in ("clock", "weather", "lensBlocked", "sunSimDeg", "sunRenderedDeg", "sunLux", "wetness", "puddle", "ev100"):
        require(data[key] == game[key], f"inconsistent {key}")
    for key in ("eyeXCm", "eyeYCm", "eyeZCm", "yawDeg", "pitchDeg", "fovDeg"):
        require(data["camera"][key] == game["cameraPose"][key], f"inconsistent camera {key}")
    match(data, {"preset": label, "size": [width, height]})
    match(game, {"schemaVersion": 1, "graphicsQualityPreset": label, "effectivePreset": label,
                 "scalabilityLevel": 3 if preset == "epic" else 0, "activeUpscalerRenderer": "TSR",
                 "seed": "20260101", "lensBlocked": False})
    for prefix in ("expected", "observedViewport", "observedBackbuffer"):
        match(game, {prefix + "Width": width, prefix + "Height": height})
    check(number(game, "screenPercentageActual") == number(game, "renderScalePct") == 100, "wrong render scale")
    if not any(argument.startswith("-ExecCmds") for argument in extra):  # a trial may change them on purpose
        for key in OCCLUSION_KEYS:
            number(game["occlusion"], key)
        wrong = wrong_settings(game["occlusion"], label)
        check(not wrong, "; ".join(wrong))
    check_pose(game, view)
    check_doors(game, view)
    hour, season, day, weather = capture.CONDITIONS[base]
    match(game["clock"], {"year": 1, "season": season, "day": day})
    # steps_for restores the clock and waits another 12 frames with simulation running.
    tick = number(game["clock"], "tickInDay")
    check(type(tick) is int and 0 <= tick - round(hour * capture.TICKS_PER_HOUR) <= capture.CLOCK_TOLERANCE_TICKS, "wrong clock")
    check_sky(game, weather, control)
    row.update(frameId=game["frameId"], dirtyAtCapture=data["build"]["dirty"],
               captureMethod=game["captureMethod"], tickInDay=game["clock"]["tickInDay"],
               lampWeight=number(game, "lampWeight"), ev100=number(game, "ev100"), sunSimDeg=number(game, "sunSimDeg"),
               sunRenderedDeg=number(game, "sunRenderedDeg"))
    record_controls(game, row, extra)


def inspect(source, build, method, preset, view, condition, extra):
    folder = METHODS[method][0] + preset
    if extra:
        tag = hashlib.sha256(json.dumps(extra).encode()).hexdigest()[:12]
        folder = f"diagnostics/{tag}/{folder}"
    name = f"{folder}/{view}__{condition}.png"
    path = source / name
    row = {"file": name, "preset": preset, "view": view, "condition": condition,
           "diagnosticOnly": bool(extra or "-" in condition or view in capture.CONTROL_ONLY or view in capture.STUDIES),
           "control": condition.partition("-")[2] or None, "status": "READY", "artVerdict": None}
    try:
        require(path.is_file(), "missing frame")
        blob = path.read_bytes()
        row["sha256"] = hashlib.sha256(blob).hexdigest()
        with Image.open(io.BytesIO(blob), formats=["PNG"]) as image:
            row["size"] = list(image.size)
            check(image.size == NATIVE[preset][1:], "wrong native resolution")
            image.verify()
        with Image.open(io.BytesIO(blob), formats=["PNG"]) as image:
            # Decode the complete raster too. A valid PNG header and CRC alone are insufficient.
            rgb = image.convert("RGB")
            check(any(lo != hi for lo, hi in rgb.getextrema()), "uniform frame")
            hist = rgb.convert("L").histogram()
            check(sum(i * n for i, n in enumerate(hist)) >= 2 * sum(hist), "black frame")
            row["whiteLumaFraction"] = hist[255] / sum(hist)
        require(path.with_suffix(".json").is_file(), "missing sidecar")
        meta = path.with_suffix(".json").read_bytes()
        row["metaSha256"] = hashlib.sha256(meta).hexdigest()
        check_metadata(read_json(meta), row, build, method, extra)
    except Mismatch as exc:
        row.update(status="FAIL", reason=str(exc))
    except KeyError as exc:
        row.update(status="BLOCKED", reason=f"missing {exc.args[0]}")
    except (OSError, SyntaxError, ValueError, TypeError, OverflowError, RecursionError, Image.DecompressionBombError) as exc:
        row.update(status="BLOCKED", reason=type(exc).__name__ if isinstance(exc, OSError) else str(exc))
    return row


def same_sky(left, right):
    return all(math.dist(value, right[key]) <= .0001 if isinstance(value, list) else abs(value - right[key]) <= .0001
               for key, value in left.items())


def check_lamp_comparisons(rows):
    """Only compare one switch at a time against the matched, unmodified lamp view."""
    references = {(r["preset"], r["view"], r["condition"]): r for r in rows if not r["control"]}
    for row in rows:
        if row["status"] != "READY" or row["control"] not in LAMP_CONTROLS:
            continue
        if not row.get("diagnostics", {}).get("fixedApplied"):
            row["comparison"] = {"kind": "adaptive diagnostic only"}
            continue
        base = row["condition"].partition("-")[0]
        anchor = references.get((row["preset"], row["view"], base))
        if not anchor or anchor["status"] != "READY":
            row.update(status="BLOCKED", reason="missing or invalid fixed lamp reference")
            continue
        row["comparison"] = {"kind": "fixed reference", "file": anchor["file"], "sha256": anchor["sha256"],
                             "metaSha256": anchor["metaSha256"]}
        expected_tick = round(capture.CONDITIONS[base][0] * capture.TICKS_PER_HOUR)
        expected_ev = {"rain": -2.91, "noon": 0}.get(base)
        expected_weight = {"rain": .5, "noon": 0}.get(base)
        if not (row["clockPaused"] and anchor["clockPaused"] and row["tickInDay"] == anchor["tickInDay"] == expected_tick):
            row.update(status="FAIL", reason="lamp comparison clock not held")
        elif expected_ev is not None and abs(row["diagnostics"]["fixedEV100"] - expected_ev) > .0001:
            row.update(status="FAIL", reason="wrong lamp comparison exposure")
        elif expected_weight is not None and any(abs(r["lampWeight"] - expected_weight) > .0001 for r in (row, anchor)):
            row.update(status="FAIL", reason="wrong lamp comparison schedule")
        elif abs(row["lampWeight"] - anchor["lampWeight"]) > .0001 or not same_sky(row["sky"], anchor["sky"]):
            row.update(status="FAIL", reason="sky or lamp schedule changed")
        elif row["control"] in ("noemission", "nobloom") and (
                abs(row["lampSpillWeight"] - anchor["lampSpillWeight"]) > .0051
                or abs(row["hallLampIntensity"] - anchor["hallLampIntensity"]) > .32):
            row.update(status="FAIL", reason="lamp spill changed with emission or bloom")
        elif abs(row["ev100"] - anchor["ev100"]) > .02:
            row.update(status="FAIL", reason="lamp comparison exposure changed")


def check_series(rows):
    # Different registered poses or hours cannot be proved by the same file, even with rewritten sidecars.
    seen = {}
    for row in rows:
        if row["status"] == "READY":
            seen.setdefault(row["sha256"], []).append(row)
    for group in seen.values():
        if len({(capture.pose(r["view"]), r["condition"].partition("-")[0]) for r in group}) > 1:
            for row in group:
                row.update(status="BLOCKED", reason="same PNG at different poses or conditions")
    staff = [row for row in rows if row["status"] == "READY" and "receiverZCm" in row]
    heights = [row["receiverZCm"] for row in staff]
    if heights and max(heights) - min(heights) > .1:
        for row in staff:
            row.update(status="FAIL", reason="staff receiver moved between shots")
    check_lamp_comparisons(rows)


def audit(source, build, method, presets, views, conditions, stage=None, *, fixed_ev=None, neutral=False):
    require(views and presets and conditions, "empty selection")
    extra = []
    if fixed_ev is not None:
        require(-10 <= fixed_ev <= 20, "fixed EV100 must be between -10 and 20")
        extra.append(f"-MurimFixedEV={fixed_ev:.6f}")
    if neutral:
        extra.append("-MurimNeutral")
    require(not extra or method == "editor-offscreen", "fixed and neutral trials require editor-offscreen")
    keys = BUILD_KEYS + (("packageSha256",) if METHODS[method][0] else ())
    for key in keys:
        size = 40 if key == "commit" else 64
        require(isinstance(build.get(key), str) and re.fullmatch(f"[a-f0-9]{{{size}}}", build[key]),
                f"missing or invalid build {key}")
    identity = {key: build[key] for key in keys}
    rows = [inspect(source, identity, method, p, v, c, extra) for p in presets for c in conditions for v in views]
    check_series(rows)
    for row in rows:
        if row["status"] == "READY" and row["dirtyAtCapture"]:
            row.update(status="DIAGNOSTIC", reason="taken with uncommitted changes, no commit contains this build")
    release = all(row["status"] == "READY" for row in rows)
    return {"schemaVersion": 1, "stage": stage or ("A" if neutral else "B"), "method": method,
            "scope": "inspection stills only", "evidence": "committed build" if release else "not release evidence",
            "owner": "Implementer", "build": identity, "diagnosticArguments": extra,
            "counts": dict(Counter(row["status"] for row in rows)), "shots": rows}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, default=capture.SHOTS)
    parser.add_argument("--output", type=Path, help="New JSON file. Defaults to stdout.")
    parser.add_argument("--build-manifest", type=Path, help="Trusted capture-time build_facts() JSON")
    parser.add_argument("--method", choices=METHODS, default="editor-offscreen")
    parser.add_argument("--stage", choices=("A", "B"), help="Defaults to A for neutral forms and B otherwise")
    parser.add_argument("--fixed-ev", type=float, help="Expected diagnostic exposure in EV100")
    parser.add_argument("--neutral", action="store_true", help="Expect the lighting-only material override")
    parser.add_argument("--diagnostic", action="store_true", help="Accept frames of an uncommitted build, for trials only")
    parser.add_argument("--preset", choices=(*NATIVE, "both"), default="both")
    parser.add_argument("--views", default="review")
    parser.add_argument("--conditions", default=",".join(capture.CHECKS.values()))
    args = parser.parse_args(argv)
    if METHODS[args.method][0] and not args.build_manifest:
        parser.error("packaged evidence needs --build-manifest with the packaged executable hash")
    views = ([v for v in capture.VIEWS if v not in capture.CONTROL_ONLY]
             if args.views == "review" else capture.select(args.views))
    conditions = args.conditions.split(",")
    valid = set(capture.CONDITIONS) | {f"{b}-{c}" for b in capture.CONDITIONS for c in capture.CONTROLS}
    if len(set(conditions)) != len(conditions) or not set(conditions) <= valid:
        parser.error("unknown or repeated condition")
    presets = list(NATIVE) if args.preset == "both" else [args.preset]
    if not args.build_manifest and (fault := stale(capture.ROOT)):
        parser.error(f"{fault}, or name the capture-time build with --build-manifest")
    try:
        build = read_json(args.build_manifest.read_bytes()) if args.build_manifest else capture.build_facts()
        report = audit(args.source, build, args.method, presets, views, conditions, args.stage,
                       fixed_ev=args.fixed_ev, neutral=args.neutral)
        if args.diagnostic:
            report["evidence"] = "diagnostic"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("x", encoding="utf-8", newline="\n") as out:
                json.dump(report, out, indent=2)
                out.write("\n")
        else:
            print(json.dumps(report, indent=2))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    counts = report["counts"]
    print("DIAGNOSTIC stills, not release evidence" if args.diagnostic or "DIAGNOSTIC" in counts else "Still evidence",
          counts, file=sys.stderr)
    blocked = "BLOCKED" in counts or ("DIAGNOSTIC" in counts and not args.diagnostic)
    return 1 if "FAIL" in counts else 2 if blocked else 0


if __name__ == "__main__":
    raise SystemExit(main())
