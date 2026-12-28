"""Sample a seeded, unforced spring shower and drying on the same SJ-05 paving.

  python tools/shuangjin/engine/weather_pass.py --preset both --view SJ-05-ridge
  python tools/shuangjin/engine/weather_pass.py --view SJ-05-street --dry-run

advance_ticks runs the normal weather model one tick at a time. Only selected
moments are rendered. These are accelerated offscreen diagnostics, not footage
of a normal-speed transition, a precise 18:30 fixture or a Stage C verdict.
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture  # noqa: E402
from tools.shuangjin.engine import audit_evidence as audit  # noqa: E402

# For seed 52 the spring Markov draws are .9754 (rain), 8504 hold ticks,
# .2349 (clear), 17830 hold ticks. First clear lasts 7200 ticks, blends 1800.
# These are cumulative *skips*. The clock also ticks during each render/settle.
SEED = 52
STATES = (("Clear", "Clear"), ("Clear", "Rain"), ("Rain", "Rain"), ("Rain", "Clear"), ("Clear", "Clear"))
STOPS = (("dry", 6400, 0), ("onset", 7320, 1), ("first-pool", 8100, 1),
         ("filling", 9600, 2), ("wet", 11700, 2), ("full", 14000, 2),
         ("nostreaks", 14000, 2), ("restored", 14000, 2), ("clearing", 17700, 3),
         ("draining", 19100, 4), ("receding", 20700, 4), ("dry-crown", 23000, 4),
         ("last-pool", 26000, 4), ("dry-again", 27700, 4))


def script(preset, view, stem):
    plan = capture.script(stem, [], [], preset)
    plan["kind"] = "Measure"
    steps = plan["steps"]
    steps.pop()  # quit_app
    steps.insert(0, {"op": "wait_ready"})
    x, y, z, yaw, pitch = capture.pose(view)
    steps += [{"op": "set_camera_pose", "x": x, "y": y, "z": z, "yaw": yaw, "pitch": pitch},
              {"op": "wait_frames", "frames": capture.FIRST_SETTLE_FRAMES}, {"op": "wait_ready"}]
    previous = 0
    for name, ticks, _ in STOPS:
        if name in ("nostreaks", "restored"):
            steps.append(capture.layer_step("weather_sprites", name == "restored"))
        if ticks > previous:
            steps.append({"op": "advance_ticks", "ticks": ticks - previous})
        previous = ticks
        filename = f"{stem}-{name}.png"
        steps += [{"op": "wait_frames", "frames": capture.SETTLE_FRAMES},
                  {"op": "capture_screenshot", "output": filename}]
        plan["evidence"].append(filename)
    steps.append({"op": "quit_app"})
    return plan


def check_shower(game, phase, name):
    """Require every observed transition, including both partial blends and the sprite control."""
    sky, flags = game["weather"], game["overrides"]
    current, target = STATES[phase]
    audit.match(sky, {"state": target, "currentState": current, "targetState": target})
    audit.number(sky, "snow", 0, 0)
    audit.match(flags, {"forcedWeather": False, "precipitationSettled": False})
    history = game["weatherHistory"]
    audit.require(game["weatherHistoryTruncated"] is False and len(history) == phase + 1, "incomplete history")
    previous = -1
    for event, (before, after) in zip(history, STATES):
        audit.match(event, {"currentState": before, "targetState": after, "forcedWeather": False})
        frame = audit.number(event, "frameId", 0, game["frameId"])
        audit.require(frame > previous, "out of order weather history")
        previous = frame
        audit.number(event, "tickInDay", 0, 43199)
        for key in ("simWetness", "simPuddle"):
            audit.number(event, key, 0, 1)
    rain = audit.number(sky, "rain", 0, 1)
    alpha = audit.number(sky, "blendAlpha", 0, 1)
    if current != target:
        expected = alpha if target == "Rain" else 1 - alpha
        audit.check(0 < rain < 1 and abs(rain - expected) < 1e-6, "missing gradual rain transition")
    else:
        audit.check(alpha == 1 and rain == int(target == "Rain"), "unexpected precipitation")
    if rain:
        audit.match(flags, {"rainHidden": name == "nostreaks"})
    for key in ("mist", "windStrength", "windGustStrength", "morningMistWeight"):
        audit.number(sky, key, 0, 1)
    for key in ("windX", "windY", "windTime"):
        audit.number(sky, key)
    # The hook reads the material parameter collection snapshot and the simulation separately.
    for material, sim in (("wetness", "simWetness"), ("puddle", "simPuddle")):
        delta = abs(audit.number(game, material, 0, 1) - audit.number(sky, sim, 0, 1))
        audit.check(delta < 1e-6, f"MPC {material} disagrees with simulation")


def check_sequence(rows):
    """The slab must begin dry, accumulate before saturation and dry ahead of the basin."""
    wet = [r["wetness"] for r in rows]
    pool = [r["puddle"] for r in rows]
    audit.check(wet[0] == pool[0] == pool[1] == 0 < wet[1] < wet[2] < wet[3] < wet[4] == 1,
                "missing dry start or wetting before saturation")
    audit.check(0 < pool[2] < pool[3] < pool[4] < pool[5] == 1, "missing progressive basin fill")
    audit.check(all(r["wetness"] == r["puddle"] == 1 for r in rows[5:8]), "water lost in streak control")
    audit.check(1 > wet[8] > wet[9] > wet[10] > wet[11] == wet[12] == wet[13] == 0, "missing slab dry-down")
    audit.check(1 >= pool[8] > pool[9] > pool[10] > pool[11] > pool[12] > pool[13] == 0,
                "missing basin retention or drainage")
    for a, b in zip(rows, rows[1:]):
        audit.check(a["frameId"] < b["frameId"] and a["tick"] < b["tick"], "nonmonotonic capture")
        audit.check(b["history"][:len(a["history"])] == a["history"], "history changed between captures")
    audit.check(len({r["sha256"] for r in rows}) == len(rows), "repeated screenshot")


def inspect(folder, stem, preset, view, rows):
    label, width, height = audit.NATIVE[preset]
    for name, _, phase in STOPS:
        png = folder / f"{stem}-{name}.png"
        sidecar = png.with_suffix(".meta.json")
        game = audit.read_json(sidecar.read_bytes())
        audit.match(game, {"schemaVersion": 1, "checkId": stem, "runId": stem, "filename": png.name,
                           "captureMethod": "offscreenViewport", "packaged": False, "seed": str(SEED),
                           "graphicsQualityPreset": label, "effectivePreset": label, "activeUpscalerRenderer": "TSR",
                           "scalabilityLevel": 3 if preset == "epic" else 0})
        for prefix in ("expected", "observedViewport", "observedBackbuffer"):
            audit.match(game, {prefix + "Width": width, prefix + "Height": height})
        audit.check(game["screenPercentageActual"] == game["renderScalePct"] == 100, "unexpected render scale")
        with Image.open(png, formats=["PNG"]) as image:
            audit.check(image.size == (width, height), "wrong PNG resolution")
            hist = image.convert("L").histogram()
            audit.check(sum(bool(n) for n in hist) > 1, "uniform frame")
        clock, sky = game["clock"], game["weather"]
        audit.match(clock, {"year": 1, "season": 0, "paused": False})
        tick = (audit.number(clock, "day", 1, 2) - 1) * 43200 + audit.number(clock, "tickInDay", 0, 43199)
        row = dict(name=name, file=png.name, sha256=capture.digest(png), metadataSha256=capture.digest(sidecar),
                   frameId=audit.number(game, "frameId", 0), tick=tick, rain=sky["rain"],
                   history=game["weatherHistory"], wetness=game["wetness"], puddle=game["puddle"],
                   simWetness=sky["simWetness"], simPuddle=sky["simPuddle"], sheltered=game["sheltered"],
                   lensBlocked=game["lensBlocked"], nearPlaneHitDistanceCm=game["nearPlaneHitDistanceCm"],
                   rainHidden=game["overrides"].get("rainHidden"),
                   blackFraction=hist[0] / sum(hist), whiteFraction=hist[255] / sum(hist), ev100=game["ev100"])
        rows.append(row)
        print(f"{name}: tick={tick} rain={row['rain']:.3f} MPC={row['wetness']:.3f}/{row['puddle']:.3f} "
              f"sim={row['simWetness']:.3f}/{row['simPuddle']:.3f} blocked={row['lensBlocked']} "
              f"shelter={row['sheltered']} white={row['whiteFraction']:.4%} black={row['blackFraction']:.4%}")
        audit.check(game["lensBlocked"] is False, f"blocked lens at {name}")
        audit.check_pose(game, view)
        audit.check_light(game, "", forced=False)
        check_shower(game, phase, name)
    check_sequence(rows)


def take(preset, view, dry_run, diagnostic=False):
    stem = f"XW-{preset}-{uuid.uuid4().hex[:12]}"
    plan = script(preset, view, stem)
    width, height = plan["resolution"]
    print(f"{view} {preset} {width}x{height}, seed {SEED}, {len(STOPS)} stills", flush=True)
    if dry_run:
        return
    audit.require(capture.map_is_inspected(), "map inspection missing or stale")
    build = capture.build_facts()
    audit.require(all(build.get(k) for k in audit.BUILD_KEYS), "missing build provenance")
    evidence = capture.evidence(build, diagnostic)
    folder = capture.SHOTS / "weather" / stem
    folder.mkdir(parents=True)
    path = folder / "script.json"
    capture.write(path, plan)
    args = [capture.MAP, "-game", f"-PlaytestScript={path.relative_to(capture.ROOT).as_posix()}",
            f"-PlaytestRunId={stem}", f"-ForceSeed={SEED}", f"-MurimPlaytestIni=Saved/Playtest/{stem}.ini",
            "-RenderOffscreen", "-MurimNoCursorWarp", "-Windowed", f"-ResX={width}", f"-ResY={height}", "-ForceRes",
            "-nosound", "-nosplash", "-unattended", "-usefixedtimestep", "-fps=30", "-Deterministic", "-devlog",
            "-stdout", "-FullStdOutLogOutput"]
    session = dict(schemaVersion=1, runId=stem, view=view, preset=preset, build=build, evidence=evidence, arguments=args,
                   scriptSha256=capture.digest(path), sampling="accelerated simulation, unforced weather")
    capture.write(folder / "session.json", session)
    print(folder.relative_to(capture.ROOT), flush=True)
    result = capture.launch(args, stem + ".log", {}, success="Playtest script finished: PASS")
    audit.require(result == 0, f"engine failed for {stem}")
    for name in plan["evidence"]:
        raw = capture.HOOK_OUT / name
        raw.rename(folder / name)
        raw.with_suffix(".meta.json").rename(folder / raw.with_suffix(".meta.json").name)
    audit.require(build == capture.build_facts(), "build changed during capture")
    report = dict(schemaVersion=1, runId=stem, evidence=evidence, sessionSha256=capture.digest(folder / "session.json"), samples=[],
                  artVerdict=None, review="Check rain in shelter, streak clipping, runoff and local material response.")
    try:
        inspect(folder, stem, preset, view, report["samples"])
        report["status"] = "DIAGNOSTIC" if diagnostic else "READY"
    except (OSError, ValueError, OverflowError, TypeError, KeyError) as error:
        report.update(status="FAIL" if isinstance(error, audit.Mismatch) else "BLOCKED", reason=str(error))
        raise
    finally:
        with (folder / "report.json").open("x", encoding="utf-8") as out:
            json.dump(report, out, indent=1, allow_nan=False)
    print(f"{stem} confirmed simulated rainfall and drainage. Review the native frames for visual acceptance.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--preset", choices=[*audit.NATIVE, "both"], default="both")
    parser.add_argument("--view", choices=("SJ-05-ridge", "SJ-05-street"), default="SJ-05-ridge")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--diagnostic", action="store_true",
                        help="allow an uncommitted build, for trials. The report says that it is no release evidence")
    args = parser.parse_args(argv)
    try:
        for preset in audit.NATIVE if args.preset == "both" else (args.preset,):
            take(preset, args.view, args.dry_run, args.diagnostic)
    except (OSError, ValueError, OverflowError, TypeError, KeyError) as error:
        print(f"Weather pass incomplete: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
