"""One fixed view of the upper terrace in a running editor game. Diagnostic only (DEC-161 and DEC-171).

  python -B -m tools.shuangjin.residents.lane_cost
  python -B -m tools.shuangjin.residents.lane_cost --snapshot --hour 6 9 14 19 22
  python -B -m tools.shuangjin.residents.lane_cost --tour
  python -B -m tools.shuangjin.residents.lane_cost --pickup
  python -B -m tools.shuangjin.residents.lane_cost --crossing
  python -B -m tools.shuangjin.residents.lane_cost --opening
  python -B -m tools.shuangjin.residents.lane_cost --gate
  python -B -m tools.shuangjin.residents.lane_cost --preset epic --camera 17540 -15760 3090 28 -15

Run on an otherwise idle machine. Each pair uses two fresh processes. The default order is standing, lane,
lane, standing per preset. The clock advances normally from the requested hour. A fixed simulation step gives
each run the same work while the viewport renders uncapped. Only the hook's FPlatformTime wall intervals count.
The tour jumps to separate stops. The crossing follows one live departure without cuts after the first frame.
"""
import argparse
import json
import math
import re
import uuid
from pathlib import Path
from typing import NamedTuple

from tools.shuangjin.engine import audit_evidence as audit
from tools.shuangjin.engine import capture as city
from tools.shuangjin.residents import capture, capture_looks

CAMERA = (18030, -15320, 3077, -120, -13)  # cm, yaw, pitch. Facing the grower and the second basket.
GATE = (16400, -15850, 3189, 35, -16)  # From inside the orchard house towards the door.
PACK = (15845, -15729, 3175, 27, -9)  # Across the room where the carrier left his pack.
DEPARTURE = 7.3  # Warm up before the carrier leaves at tick 13091. The door begins to move about tick 13403.
WINDOW_LEAD = 7.25  # Seconds after DEPARTURE before measuring the walk.
SEED = 20260101
HZ, SECONDS, SETTLE = 60, 12, 6
TICKS_PER_SECOND = 20  # ClockConfig.json
DAY = 24 * city.TICKS_PER_HOUR
LIVE = {"sessionState": "LiveCity", "playMode": "Inspection"}
# Independent views of the same five actors in the saved city. Each line specifies hour and camera.
TOUR = [
    (10, CAMERA),
    (9, CAMERA),
    (14, (17666, -15744, 3077, 28, -15)),
    (8.5, (17300, -13125, 2804, 131, -13)),
    (10, (16182, -11900, 2601, 93, -14)),
    (15.5, (18000, -15280, 3108, -25, -15)),
    (5.7, (16573, -15330, 3180, -104, -14)),
    (5.7, (18770, -15329, 3105, 177, -13)),
    (12, (17720, -12387, 2866, -90, -19)),
    (12, (16695, -11538, 2590, 166, -22)),
    (0.5, (16421, -15740, 3215, -112, -24)),
    (5.07, (16606, -16076, 3144, 31, -9)),
    (0.5, (16583, -11921, 2649, -115, -34)),
    (0.5, (18304, -15326, 3540, -116, -21)),
    (0.5, (17293, -12530, 2908, -165, -34)),
]


class Sequence(NamedTuple):
    lead: float
    interval: int


# The capture hook takes another six frames to acknowledge each screenshot.
PICKUP = Sequence(-2.75, 7)  # Start 3.25 s after the last clock cut, just before the carrier sets off.
CROSSING = Sequence(12, 16)  # Keep the last frame beyond the close after the carrier steps back.
OPENING = Sequence(12.55, 1)  # Sample the reach and the swing at seven-frame intervals.


def clock(tick):
    offset, tick = divmod(tick, DAY)
    return dict(year=1, season=city.SPRING, day=3 + offset, tickInDay=tick)


def lead(crossing, gate):
    return crossing.lead if crossing else WINDOW_LEAD if gate else 0


def script(stem, preset, camera, hours, snapshot, *, tour=False, crossing=None, gate=False):
    plan = city.script(stem, [], [], preset)
    plan.update(kind="Measure", deterministic=True)
    steps = plan["steps"]
    steps.pop()  # quit after the last reading
    weather = dict(op="force_weather", speed=city.CLEAR, flag=True)
    for index, hour in enumerate(hours):
        pose = TOUR[index][1] if tour else camera
        steps.append(dict(op="set_camera_pose", **dict(zip(("x", "y", "z", "yaw", "pitch"), pose))))
        tick = round(hour * city.TICKS_PER_HOUR)
        extra = lead(crossing, gate)
        # Load the view and its light first. Rewind after any variable shader/streaming wait, then let
        # the residents, camera exposure and temporal history settle for a fixed number of live frames.
        steps.extend([dict(op="force_clock", flag=False, **clock(tick)), weather,
                      dict(op="wait_frames", frames=city.FIRST_SETTLE_FRAMES), dict(op="wait_ready"),
                      dict(op="force_clock", flag=False, **clock(tick - SETTLE * TICKS_PER_SECOND)), weather,
                      dict(op="wait_frames", frames=round((SETTLE + extra) * HZ)),
                      dict(op="assert_graphics_state", expectedEffectivePreset=city.PRESETS[preset][0],
                           target=city.PRESETS[preset][0], **capture.UPSCALE)])
        if not snapshot:
            # wait_frames skips perf samples and resets the wall anchor. wait_seconds counts live frames.
            steps.extend([dict(op="perf_window_begin", target=stem), dict(op="wait_seconds", durationSec=SECONDS),
                          dict(op="perf_window_end"), dict(op="sample_telemetry", target=stem, output=stem + ".json")])
        png = f"{stem}-{index}.png"
        plan["evidence"].append(png)
        steps.append(dict(op="capture_screenshot", output=png))
    if crossing:
        for index in range(1, 15):
            png = f"{stem}-{index}.png"
            plan["evidence"].append(png)
            steps.extend([dict(op="wait_frames", frames=crossing.interval), dict(op="capture_screenshot", output=png)])
    steps.append(dict(op="quit_app"))
    return plan


def launch_args(path, preset, run_id, standing):
    _, width, height = city.PRESETS[preset]
    return [city.MAP, "-game", f"-PlaytestScript={path.relative_to(city.ROOT).as_posix()}",
            f"-PlaytestRunId={run_id}", f"-ForceSeed={SEED}", f"-MurimPlaytestIni=Saved/Playtest/{run_id}.ini",
            "-RenderOffscreen", "-MurimNoCursorWarp", "-Windowed", f"-ResX={width}", f"-ResY={height}", "-ForceRes",
            "-nosound", "-nosplash", "-unattended", "-Deterministic", f"-fps={HZ}", "-NoVSync",
            "-ExecCmds=r.VSync 0,t.MaxFPS 0", "-devlog", "-stdout", "-FullStdOutLogOutput",
            *(["-MurimNoLane"] if standing else [])]


def check_clock(actual, hour, snapshot):
    audit.match(actual, dict(year=1, season=city.SPRING, paused=False))
    target = round(hour * city.TICKS_PER_HOUR) + (0 if snapshot else SECONDS * TICKS_PER_SECOND)
    # A few extra frames to acknowledge a screenshot can carry the clock past midnight.
    observed = (actual["day"] - 3) * DAY + audit.number(actual, "tickInDay", 0, DAY - 1)
    audit.require(-1 <= observed - target <= 8, f"clock {observed - target} ticks off target")


def check_pose(actual, fields, camera):
    for field, expected in zip(fields, camera):
        difference = audit.number(actual, field) - expected
        if "yaw" in field.lower():
            difference = math.remainder(difference, 360)
        audit.require(abs(difference) < .02, f"{field} differs by {difference}")


def timing(data, stem, preset, camera, hour):
    _, width, height = city.PRESETS[preset]
    audit.match(data, dict(LIVE, checkId=stem, passed=True, weather=city.CLEAR))
    check_clock(data, hour, False)
    check_pose(data, ("cameraXCm", "cameraYCm", "cameraZCm", "cameraYawDeg", "cameraPitchDeg"), camera)
    window, = data["windows"]
    count = HZ * SECONDS
    audit.match(window, dict(name=stem, season=city.SPRING, weather=city.CLEAR, wallFrameCount=count,
                             viewportWidth=width, viewportHeight=height, backbufferWidth=width,
                             backbufferHeight=height, activeUpscalerRenderer="TSR"))
    audit.number(window, "screenPercentageActual", 100, 100)
    audit.number(window, "peakDrawCalls", 1)
    elapsed = audit.number(window, "wallDurationSec", 1e-6)
    mean = audit.number(window, "meanWallFrameMs", 1e-6)
    audit.require(math.isclose(mean, 1000 * elapsed / count, rel_tol=1e-5), "inconsistent wall time")
    p50 = audit.number(window, "p50WallFrameMs", 1e-6)
    p95 = audit.number(window, "p95WallFrameMs", p50)
    return dict(fps=count / elapsed, meanMs=mean, p50Ms=p50, p95Ms=p95, frames=count, seconds=elapsed,
                endTick=data["tickInDay"])


def picture(raw, stem, run_id, preset, camera, hour, snapshot, previous=None, crossing=None):
    label, width, height = city.PRESETS[preset]
    game = audit.read_json(raw.with_suffix(".meta.json").read_bytes())
    audit.match(game, dict(LIVE, runId=run_id, checkId=stem, seed=str(SEED), filename=raw.name, packaged=False,
                           captureMethod="offscreenViewport", hudHidden=True, lensBlocked=False, effectivePreset=label,
                           observedBackbufferWidth=width, observedBackbufferHeight=height))
    audit.number(game, "screenPercentageActual", 100, 100)
    audit.match(game["weather"], dict(state="Clear", currentState="Clear", targetState="Clear"))
    audit.match(game["overrides"], dict(forcedWeather=True))
    check_pose(game["cameraPose"], ("eyeXCm", "eyeYCm", "eyeZCm", "eyeYawDeg", "eyePitchDeg"), camera)
    audit.number(game["cameraPose"], "fovDeg", 74.95, 75.05)
    if previous:
        frames = game["frameId"] - previous["frameId"]
        audit.require(crossing and frames == crossing.interval + 6, f"unexpected gap of {frames} frames")
        tick = previous["clock"]["tickInDay"] + frames * TICKS_PER_SECOND / HZ
        audit.require(abs(game["clock"]["tickInDay"] - tick) < 1.01, "clock cut between stills")
        hour = tick / city.TICKS_PER_HOUR
    check_clock(game["clock"], hour, snapshot)
    audit.require(raw.stat().st_size > 0, "missing viewport frame")
    return dict(file=raw.name, sha256=city.digest(raw), clock=game["clock"], frameId=game["frameId"],
                openDoors=game.get("openDoors", []))


def check_crossing(views, crossing=CROSSING):
    leaf = [next((door["open"] for door in view["openDoors"] if door["id"] == "D5-21_Door_01"), 0)
            for view in views]
    if crossing == PICKUP:
        first, last = (v["clock"]["tickInDay"] for v in (views[0], views[-1]))
        audit.require(first < 13091 and last >= 13144 and not any(leaf),
                      f"missed the pickup before the door opened, ticks {first} to {last}")
    elif crossing == OPENING:
        audit.require(leaf[0] == 0 and leaf[-1] == 1 and leaf == sorted(leaf) and len(set(leaf)) >= 6,
                      f"incomplete door opening {leaf}")
    else:
        audit.require(leaf[0] == leaf[-1] == 0 and max(leaf) == 1, f"incomplete door crossing {leaf}")


def check_launch(code, log, active):
    text = log.read_text(encoding="utf-8", errors="replace")
    # The first summon is always the original 24. The lane adds its copies after that.
    if fault := capture.launch_fault(code, text, 1, 24):
        raise ValueError(f"{fault}. See {log}")
    audit.require(set(re.findall(r"\[Lane\] active=(\d+)", text)) == {str(active)}, f"expected {active} on {log}")
    audit.require("Crossings ready:" in text and "Rejected invalid -MurimPlaytestIni" not in text
                  and not capture.interrupted_scripts(text) and not capture.textures_built(text),
                  f"settings or render assets unsettled, check {log}")


def take(folder, preset, camera, hours, mode, *, tour=False, crossing=None, gate=False):
    run_id = uuid.uuid4().hex
    stem = "XL-" + run_id[:12]
    path = folder / (stem + ".script.json")
    log = capture.LOGS / (stem + ".log")
    plan = script(stem, preset, camera, hours, mode == "snapshot", tour=tour, crossing=crossing, gate=gate)
    city.write(path, plan)
    city.HOOK_OUT.mkdir(exist_ok=True, parents=True)
    args = launch_args(path, preset, run_id, mode == "standing")
    label, width, height = city.PRESETS[preset]
    settings = city.ROOT / "Saved/Playtest" / (run_id + ".ini")
    settings.parent.mkdir(exist_ok=True, parents=True)
    settings.write_text("[/Script/Engine.GameUserSettings]\nVersion=5\nbUseVSync=False\nFrameRateLimit=0\n"
                        "[/Script/MurimGame.MurimUserSettings]\nWindowMode=Windowed\nbVSyncEnabled=False\n"
                        f"ResolutionWidth={width}\nResolutionHeight={height}\nGraphicsQualityPreset={label}\n",
                        encoding="utf-8")
    print(f"{preset} {mode} {stem}", flush=True)
    code = city.launch(args, log.name, {}, success="Playtest script finished: PASS")
    active = 24 if mode == "standing" else 27
    check_launch(code, log, active)
    result = dict(preset=preset, mode=mode, active=active, arguments=args, script=path.name, log=log.name, views=[])
    offset = lead(crossing, gate) * TICKS_PER_SECOND / city.TICKS_PER_HOUR
    if mode != "snapshot":
        raw = city.HOOK_OUT / (stem + ".json")
        result["timing"] = timing(audit.read_json(raw.read_bytes()), stem, preset, camera, hours[0] + offset)
        print(result["timing"], flush=True)
        raw.rename(folder / raw.name)
    for index, name in enumerate(plan["evidence"]):
        raw = city.HOOK_OUT / name
        pose = TOUR[index][1] if tour else camera
        previous = result["views"][-1] if crossing and index else None
        hour = hours[0 if crossing else index] + offset
        result["views"].append(picture(raw, stem, run_id, preset, pose, hour, mode == "snapshot", previous, crossing))
        for file in (raw, raw.with_suffix(".meta.json")):
            file.rename(folder / file.name)
        print(folder / name, flush=True)
    if crossing:
        check_crossing(result["views"], crossing)
    return result


def compare(runs):
    """Give each process equal weight. Keep individual runs and paired differences for assessing noise."""
    pairs = []
    for i in range(0, len(runs), 2):
        pair = {run["mode"]: run["timing"] for run in runs[i:i+2]}
        before, after = pair["standing"], pair["lane"]
        audit.require(before["endTick"] == after["endTick"], "different clock windows")
        pairs.append({key: after[key] - before[key] for key in ("fps", "meanMs", "p50Ms", "p95Ms")})
    return dict(laneMinusStanding=pairs, meanDelta={k: sum(p[k] for p in pairs) / len(pairs) for k in pairs[0]})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--preset", choices=[*city.PRESETS, "both"], default="both")
    parser.add_argument("--hour", type=float, nargs="+", default=[10.0])
    parser.add_argument("--camera", type=float, nargs=5, metavar=("X", "Y", "Z", "YAW", "PITCH"), default=CAMERA)
    scenes = parser.add_mutually_exclusive_group()
    scenes.add_argument("--snapshot", action="store_true", help="only take lane stills, one per hour")
    scenes.add_argument("--tour", action="store_true", help="take the preset views of work, meals and beds")
    scenes.add_argument("--pickup", action="store_const", const=PICKUP, dest="crossing",
                        help="follow the carrier picking up his wooden pack before departure")
    scenes.add_argument("--crossing", action="store_const", const=CROSSING,
                        help="follow one departure at the orchard door")
    scenes.add_argument("--opening", action="store_const", const=OPENING, dest="crossing",
                        help="inspect the first hand contact and both moving leaves at closer intervals")
    scenes.add_argument("--gate", action="store_true", help="measure the morning walk through the orchard door")
    parser.add_argument("--pairs", type=int, default=2)
    parser.add_argument("--dry-run", action="store_true", help="print editor steps without launching")
    args = parser.parse_args()
    if args.tour:
        args.snapshot = True
        args.hour = [hour for hour, _ in TOUR]
    elif args.crossing or args.gate:
        args.snapshot = bool(args.crossing)
        if args.camera == CAMERA:
            args.camera = PACK if args.crossing == PICKUP else GATE
        args.hour = [DEPARTURE]
    if not all(0 <= h < 24 for h in args.hour) or not all(map(math.isfinite, args.camera)):
        parser.error("use hours in [0,24) and finite camera coordinates")
    if args.pairs < 1 or (not args.snapshot and len(args.hour) != 1):
        parser.error("use one hour and at least one pair for timing")
    presets = list(city.PRESETS) if args.preset == "both" else [args.preset]
    if args.dry_run:
        for preset in presets:
            plan = script("preview", preset, args.camera, args.hour, args.snapshot, tour=args.tour,
                          crossing=args.crossing, gate=args.gate)
            print(json.dumps(plan, indent=2))
        return
    folder = city.ROOT / "Saved/Residents/lane" / uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    print(folder, flush=True)
    order = ["standing", "lane", "lane", "standing"]
    modes = ["snapshot"] if args.snapshot else [order[i % 4] for i in range(2 * args.pairs)]
    build = capture_looks.build_inputs()
    report = dict(build=build, toolSha256=city.digest(Path(__file__)), camera=TOUR if args.tour else args.camera,
                  hour=args.hour, leadSeconds=lead(args.crossing, args.gate), simulationHz=HZ, seed=SEED,
                  runs=[], comparisons={})
    for preset in presets:
        runs = []
        for mode in modes:
            result = take(folder, preset, args.camera, args.hour, mode, tour=args.tour, crossing=args.crossing,
                          gate=args.gate)
            audit.require(build == capture_looks.build_inputs(), "build changed during the comparison")
            runs.append(result)
            report["runs"].append(result)
            if mode != "snapshot" and len(runs) % 2 == 0:
                report["comparisons"][preset] = compare(runs)
                print(preset, report["comparisons"][preset], flush=True)
            (folder / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
