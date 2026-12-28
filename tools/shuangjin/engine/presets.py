"""PT-35: switch through all five graphics presets in the crossings city. The parent check is PT-29 (DEC-161).

  python tools/shuangjin/engine/presets.py             run the switches, validate them and board the frames
  python tools/shuangjin/engine/presets.py --low-control

Low, Medium, High, Epic, Cinematic and Low again, each at three views. The game asserts both the stored setting and the
engine's own quality level. Afterwards the last Low frames must match the first ones. Rebuild the editor after
changes to the playtest hook. Every shot needs a matching run ID, scalability level and actual occlusion settings.

Only the presets may differ between the first and the last Low. Clouds, water and gusts follow the simulation's wind
time, so every visit starts a new session, which sets wind time, clock and weather back to one state. The preset is
switched after that. A new session resets the simulation and no graphics setting, so anything a preset leaves behind is
still in the last picture. The world is not paused for this: UE keeps temporal history read-only in a paused world.

Before the first visit all three views are drawn on Low until shaders are ready, then a settled Low set is taken.
If that set differs from the first visit, or the wind time differs between first and last, the run says so instead of
blaming a preset. The --low-control run repeats the schedule with Low at every visit and waits out the frames that
PT-35 spent on shaders, so both span the same time. Run it after PT-35, passed or failed.
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE), str(HERE.parents[2] / "tests/playtest")]
import capture  # noqa: E402
from run import LOGS, ROOT, launch, map_is_inspected  # noqa: E402
from tools.shuangjin.common.frame import ue as plan_to_ue  # noqa: E402
from views import BEACON, pose  # noqa: E402

CHECK = "PT-35"
ORDER = ("Low", "Medium", "High", "Epic", "Cinematic", "Low")
# The north perimeter beam sits 5 cm below the fire deck, 1.25 m below the brazier.
# Aim at its centre on the SJ-03 sightline. The tower's own frame hides the old interior point.
FIRE_DECK_EDGE = (BEACON[0] + 2.69, BEACON[1] - 4.05, BEACON[2] - 1.25)
# view -> what must be in sight there: name and plan point
SUBJECTS = {"SJ-01-crown": ("ST_SJ01_Landing", (183, 388, 7.6)),
            "SJ-03-centre": ("LM_SignalTower", FIRE_DECK_EDGE),
            "SJ-04-hall": ("LM_MartialHall", (318, 256, 12.0))}
REPORT = f"{CHECK}-preset-parity.json"
LOG = "capture-presets.log"
OUT = capture.SHOTS / "presets"
SIZE = (1920, 1080)
MAX_LOW_DRIFT = 2.0  # mean luma difference of 255 between the first and the last Low frame
MAX_UNSETTLED = 1.0  # between the settled Low set and the first visit, taken from the same restored state
SETTLED = "settled"
# The same sky to within three frames: the clouds move 0.4 m in 0.1 of wind time.
SKY = {"windTime": .1, "windX": .001, "windY": .001, "windStrength": .001, "windGustStrength": .01}
VISIT_FRAMES = 961  # one visit without shader waits: three views of 288 frames, the switch and the new session
# UE 5.8 BaseScalability.ini GlobalIlluminationQuality and PostProcessQuality, plus the project GI overrides
# and ShadowQuality in Config/DefaultScalability.ini. On Low UseCitySkyOcclusion sets all but the Lumen one.
# The two decimals are the shadow detail under a lamp and the distance at which lamps go out.
OCCLUSION_KEYS = ("r.DistanceFieldAO", "r.AOQuality", "r.AmbientOcclusionLevels", "r.Lumen.DiffuseIndirect.Allow",
                  "r.AOSpecularOcclusionMode", "r.Shadow.Virtual.ResolutionLodBiasLocal", "r.LightMaxDrawDistanceScale")
OCCLUSION = {"Low": (1, 1, 1, 0, 0, 0., .7), "Medium": (1, 1, -1, 1, 1, 1., .75), "High": (1, 1, -1, 1, 1, 0., .9),
             "Epic": (1, 2, -1, 1, 1, 0., .82), "Cinematic": (1, 2, -1, 1, 1, 0., 1.25)}


def wrong_settings(actual, preset):
    """Every setting whose measured value is missing or not the one this preset has in the city."""
    out = []
    for name, expected in zip(OCCLUSION_KEYS, OCCLUSION[preset]):
        value = actual.get(name)
        if type(expected) is float:  # The engine keeps 0.7 as a 32-bit number.
            right = type(value) in (int, float) and abs(value - expected) <= 1e-4
        else:
            right = type(value) is int and value == expected
        if not right:
            out.append(f"expected {preset} {name}={expected}, got {value!r}")
    return out


@dataclass(frozen=True)
class Sweep:
    check: str
    order: tuple[str, ...]
    stem: str
    report: str
    diagnostic: bool = False


PT35 = Sweep(CHECK, ORDER, "presets", REPORT)
LOW_CONTROL = Sweep("XC-low-control", ("Low",) * len(ORDER), "presets-low-control", "XC-low-control-drift.json", True)


def frame(index, view, sweep=PT35):
    return f"{sweep.check}-{index}-{'Low' if index == SETTLED else sweep.order[index]}-{view}.png"


def script(sweep=PT35, pad=0):
    """`pad` idles the control before its last visit for as long as PT-35 waited on shaders."""
    hour, season, day, weather = capture.CONDITIONS["noon"]
    clock = {"op": "force_clock", "year": 1, "season": season, "day": day, "speed": 1, "flag": False,
             "tickInDay": round(hour * capture.TICKS_PER_HOUR)}
    sky = [clock, {"op": "force_weather", "speed": weather, "flag": True}]
    low = {"target": "Low", "upscaler": "TSR", "renderScale": 100.0, "sharpness": 0.35}
    steps = [*capture.open_session(), *sky, {"op": "ui_set_graphics_preset", **low}]
    for _ in range(2):  # Draw every view twice before anything counts. Shaders and textures load behind a wait.
        for view in SUBJECTS:
            x, y, z, yaw, pitch = pose(view)
            steps += [{"op": "set_camera_pose", "x": x, "y": y, "z": z, "yaw": yaw, "pitch": pitch},
                      {"op": "wait_frames", "frames": capture.FIRST_SETTLE_FRAMES}, {"op": "wait_ready"}]
    for index, preset in ((SETTLED, "Low"), *enumerate(sweep.order)):
        state = {"target": preset, "upscaler": "TSR", "renderScale": 100.0, "sharpness": 0.35}
        level = {"requestedPreset": preset, "expectedEffectivePreset": preset}
        if pad and index == len(sweep.order) - 1:
            steps.append({"op": "wait_frames", "frames": pad})
        # Restore the sky first and switch second, so nothing tidies up after the switch.
        steps += [*capture.renew_session(), *sky, {"op": "ui_set_graphics_preset", **state},
                  {"op": "wait_frames", "frames": 30}, {"op": "assert_graphics_state", **state, **level}]
        for view, (subject, point) in SUBJECTS.items():
            x, y, z, yaw, pitch = pose(view)
            px, py, pz = plan_to_ue(*point)
            steps += [{"op": "set_camera_pose", "x": x, "y": y, "z": z, "yaw": yaw, "pitch": pitch},
                      *capture.settle_light(clock, capture.FIRST_SETTLE_FRAMES)]
            if index != SETTLED:
                steps.append({"op": "probe_subject", "subjectId": subject, "x": px, "y": py, "z": pz, **level})
            steps.append({"op": "capture_screenshot", "output": frame(index, view, sweep)})
        steps.append({"op": "assert_graphics_state", **state, **level})
    return {"schemaVersion": 1, "id": sweep.check, "parent": CHECK if sweep.diagnostic else "PT-29",
            "kind": "Assert", "resolution": list(SIZE),
            "evidence": [sweep.report, *(frame(i, v, sweep) for i in (SETTLED, *range(len(sweep.order))) for v in SUBJECTS)],
            "steps": [*steps, {"op": "audit_coverage", "output": sweep.report}, {"op": "quit_app"}]}


def read_evidence(path, run_id, sweep=PT35):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or type(data.get("schemaVersion")) is not int or data["schemaVersion"] != 1:
        raise ValueError(f"expected a {sweep.check} schema 1 record")
    if data.get("checkId") != sweep.check or not run_id or data.get("runId") != run_id:
        raise ValueError("stale or missing check or run ID")
    return data


def check_probes(run_id, sweep=PT35):
    from evidence.validators import validate_pt29_effective_presets

    try:
        report = read_evidence(capture.HOOK_OUT / sweep.report, run_id, sweep)
    except (OSError, ValueError) as error:
        return [f"{sweep.report}: {error}"]
    records = report.get("records")
    count = len(sweep.order) * len(SUBJECTS)
    if not isinstance(records, list) or len(records) != count or report.get("entryCount") != count:
        return [f"{sweep.report}: expected {count} subject probes"]
    # PT-29 requires all five presets. The diagnostic has exactly six Low visits instead.
    faults = [] if sweep.diagnostic else validate_pt29_effective_presets(records)
    expected = ((preset, subject) for preset in sweep.order for subject, _ in SUBJECTS.values())
    for index, (record, (preset, subject)) in enumerate(zip(records, expected)):
        if not isinstance(record, dict):
            faults.append(f"probe {index}: expected a subject record")
            continue
        if record.get("subjectId") != subject or any(
                record.get(key) != preset for key in ("requestedPreset", "effectivePreset", "qualityPreset")):
            faults.append(f"probe {index}: expected {subject} requested and effective on {preset}")
        # HandleProbeSubjectStep requires at least three of its four anchors in sight.
        fraction = record.get("visibleAnchorFraction")
        if record.get("obstructed") is not False or isinstance(fraction, bool) or fraction not in (0.75, 1.0):
            faults.append(f"probe {index}: {subject} visibility not confirmed on {preset}")
    return faults


def check_frame(path, view, preset, run_id, sweep=PT35, *, frames=None):
    """Verify one hook sidecar and decode the actual PNG. Only Low needs a comparison image."""
    from PIL import Image
    from tools.shuangjin.engine.recover import check_still

    meta = read_evidence(path.with_suffix(".meta.json"), run_id, sweep)
    level = meta.get("scalabilityLevel")
    scale = meta.get("renderScalePct")
    if type(level) is not int or level != ORDER.index(preset) or scale != 100:
        raise ValueError(f"expected {preset} at 100% render scale, got level {level!r} at {scale}%")
    if (meta.get("seed") != "20260101" or meta.get("packaged") is not False
            or meta.get("captureMethod") != "offscreenViewport"):
        raise ValueError("expected the seeded offscreen editor viewport")
    if type(meta.get("frameId")) is not int or meta["frameId"] < 0:
        raise ValueError("missing or invalid frame ID")
    grey = check_still(path, meta, sweep.check, view, "noon", preset, *SIZE)
    actual = meta.get("occlusion")
    if frames is not None:
        # Keep the measured state when a switch fails to restore the expected settings.
        sky = meta["weather"]
        frames.append(dict(filename=path.name, frameId=meta["frameId"], view=view, preset=preset, occlusion=actual,
                           tickInDay=meta["clock"]["tickInDay"], sky={key: sky.get(key) for key in SKY}))
    if not isinstance(actual, dict):
        raise ValueError("missing occlusion settings")
    if wrong := wrong_settings(actual, preset):
        raise ValueError(wrong[0])
    return meta["frameId"], grey.resize((960, 540), Image.BILINEAR) if preset == "Low" else None


def sky_differs(first, last):
    """What in the restored state does not match. Two such frames cannot judge a preset."""
    faults = [key for key, limit in SKY.items()
              if type(first["sky"][key]) not in (int, float) or type(last["sky"][key]) not in (int, float)
              or not abs(first["sky"][key] - last["sky"][key]) <= limit]
    return faults + ["clock"] * (abs(first["tickInDay"] - last["tickInDay"]) > 3)


def difference(a, b):
    from PIL import ImageChops, ImageStat

    return ImageStat.Stat(ImageChops.difference(a, b)).mean[0]


def validate(run_id, sweep=PT35, *, measurements=None):
    """Check all 18 frames against the switch sequence, including both visits to Low, and the settled set before it."""
    faults = check_probes(run_id, sweep)
    settled, unsettled, first, drift_by_view, frames, start = {}, {}, {}, {}, [], []
    previous = -1
    for view in SUBJECTS:
        path = capture.HOOK_OUT / frame(SETTLED, view, sweep)
        try:
            previous, low = check_frame(path, view, "Low", run_id, sweep, frames=start)
            settled[view] = low, start[-1]
        except (OSError, ValueError) as error:
            faults.append(f"{path.name}: {error}")
    for index, preset in enumerate(sweep.order):
        for view in SUBJECTS:
            path = capture.HOOK_OUT / frame(index, view, sweep)
            try:
                frame_id, low = check_frame(path, view, preset, run_id, sweep, frames=frames)
            except (OSError, ValueError) as error:
                faults.append(f"{path.name}: {error}")
                continue
            if frame_id <= previous:
                faults.append(f"{path.name}: repeated or out-of-order frame {frame_id} after {previous}")
            previous = frame_id
            if index == 0:
                first[view] = low, frames[-1]
                if view in settled:
                    unsettled[view] = difference(settled[view][0], low)
                    moved = sky_differs(settled[view][1], frames[-1])
                    if moved or unsettled[view] > MAX_UNSETTLED:
                        faults.append(f"{view}: no settled start, {unsettled[view]:.2f} of 255 before any switch"
                                      f"{', different ' + ', '.join(moved) if moved else ''}. Run again on the warm cache")
            if index != len(sweep.order) - 1 or view not in first:
                continue
            drift = difference(first[view][0], low)
            drift_by_view[view] = drift
            print(f"{view}: last Low differs from first Low by {drift:.2f} of 255")
            moved = sky_differs(first[view][1], frames[-1])
            if moved:
                faults.append(f"{view}: sky not restored, different {', '.join(moved)}. This run cannot judge the presets")
            elif drift > MAX_LOW_DRIFT and not sweep.diagnostic:
                faults.append(f"{view}: Low did not come back, difference {drift:.2f}")
    if measurements is not None:
        measurements.update(frames=frames, lowDrift=drift_by_view, startDrift=unsettled, diagnosticOnly=sweep.diagnostic,
                            maxLowDrift=None if sweep.diagnostic else MAX_LOW_DRIFT, elapsedFrames=elapsed(frames, sweep))
    return faults


def elapsed(frames, sweep):
    """Game frames between the first and the last Low of the first view."""
    ids = {entry["filename"]: entry["frameId"] for entry in frames}
    ends = [ids.get(frame(i, next(iter(SUBJECTS)), sweep)) for i in (0, len(sweep.order) - 1)]
    return None if None in ends else ends[1] - ends[0]


def last_sweep(build):
    """Elapsed frames of the newest PT-35 run of this build, passed or failed. The control has to span the same time."""
    records = [OUT / REPORT, *(ROOT / "Saved/Crossings").glob(f"{PT35.stem}-failure-*.json")]
    for path in sorted((p for p in records if p.is_file()), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if data.get("build") == build and data.get("checkId") == CHECK and type(data.get("elapsedFrames")) is int:
            return data["elapsedFrames"]
    return None


def clear_raw(names):
    """Remove what an earlier run left in the hook's folder, so that only new frames can be judged."""
    for name in names:
        raw = capture.HOOK_OUT / name
        raw.unlink(missing_ok=True)
        if raw.suffix == ".png":
            raw.with_suffix(".meta.json").unlink(missing_ok=True)


def play(path, run_id, sweep, log_name):
    # RequestQuit can exit with status zero even when an in-game graphics assertion failed.
    return launch([capture.MAP, "-game", f"-PlaytestScript={path.relative_to(ROOT).as_posix()}", "-ForceSeed=20260101",
                   f"-PlaytestRunId={run_id}",
                   f"-MurimPlaytestIni=Saved/Playtest/crossings_{sweep.stem}.ini", "-RenderOffscreen",
                   "-MurimNoCursorWarp", "-Windowed", f"-ResX={SIZE[0]}", f"-ResY={SIZE[1]}", "-ForceRes", "-nosound",
                   "-nosplash", "-unattended", "-usefixedtimestep", "-fps=30", "-Deterministic", "-devlog", "-stdout",
                   "-FullStdOutLogOutput"],
                  log_name, {}, success="Playtest script finished: PASS")


def check_run(measurements, span, log_name, build):
    """Faults of the run itself: the control's length, the map, the game's own assertions and the build under it."""
    faults = []
    if span:
        measurements.update(presetSweepFrames=span)
        if not measurements["elapsedFrames"] or abs(measurements["elapsedFrames"] / span - 1) > .05:
            faults.append(f"control spans {measurements['elapsedFrames']} frames against {span} in PT-35, no fair comparison")
    log_path = LOGS / log_name
    log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
    loaded = any(line.endswith(f"Load map complete {capture.MAP}") for line in log.splitlines())
    if not loaded or "Playtest script finished: FAIL" in log or "Playtest script finished: PASS" not in log:
        faults.append("map load or in-game assertions failed")
    if capture.build_facts() != build:
        faults.append("build changed during the preset check")
    return faults


def publish(folder, sweep, report, build):
    """Move the accepted frames to their folder, each with its record, then write the report and the board."""
    folder.mkdir(parents=True, exist_ok=True)
    moved = []
    for index, preset in ((SETTLED, "Low"), *enumerate(sweep.order)):
        for view in SUBJECTS:
            raw = capture.HOOK_OUT / frame(index, view, sweep)
            moved.append(raw.replace(folder / raw.name))
            capture.record(moved[-1], raw.with_suffix(".meta.json"), view, "noon", preset.lower(), build)
    capture.write(folder / sweep.report, report)
    capture.sheet(moved, ROOT / f"Saved/Previews/engine/{sweep.stem}.jpg", columns=len(SUBJECTS), width=800)
    return moved


def main(argv=()) -> int:
    from tools.shuangjin.engine.audit_evidence import BUILD_KEYS

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--low-control", action="store_true",
                        help="measure first-to-last drift with Low set at every visit, separately from PT-35")
    parser.add_argument("--diagnostic", action="store_true",
                        help="allow an uncommitted build, for trials. The report says that it is no release evidence")
    args = parser.parse_args(argv)
    sweep = LOW_CONTROL if args.low_control else PT35
    folder = OUT.with_name(sweep.stem) if sweep.diagnostic else OUT
    log_name = f"capture-{sweep.stem}.log" if sweep.diagnostic else LOG
    if not map_is_inspected():
        print("refusing to run: the map has not passed run.py inspect")
        return 1
    build = capture.build_facts()
    missing = [key for key in BUILD_KEYS if not build.get(key)]
    if missing:
        print("refusing to run: missing build identity", ", ".join(missing))
        return 1
    try:
        evidence = capture.evidence(build, args.diagnostic)
    except ValueError as error:
        print("refusing to run:", error)
        return 2
    path = ROOT / f"Saved/Crossings/scripts/{sweep.stem}.json"
    span = last_sweep(build) if sweep.diagnostic else None
    if sweep.diagnostic and span is None:
        print("no PT-35 run of this build to match, the control spans its own schedule only")
    plan = script(sweep, max(0, (span or 0) - VISIT_FRAMES * (len(sweep.order) - 1)))
    capture.write(path, plan)
    run_id = uuid.uuid4().hex
    clear_raw(plan["evidence"])
    code = play(path, run_id, sweep, log_name)
    measurements = dict(schemaVersion=1, checkId=sweep.check, runId=run_id, build=build, exitCode=code,
                        evidence=evidence)
    faults = validate(run_id, sweep, measurements=measurements)
    faults += check_run(measurements, span, log_name, build)
    if code or faults:
        failure = ROOT / f"Saved/Crossings/{sweep.stem}-failure-{run_id}.json"
        capture.write(failure, dict(measurements, status="FAIL", faults=faults))
        for fault in faults:
            print("FAULT", fault)
        print(f"{sweep.check} FAIL: launch status {code}. Measurements in {failure.relative_to(ROOT)}.")
        print("Raw evidence left in", capture.HOOK_OUT.relative_to(ROOT))
        return code or 1
    report = read_evidence(capture.HOOK_OUT / sweep.report, run_id, sweep)
    status = "DIAGNOSTIC" if sweep.diagnostic or args.diagnostic else "PASS"
    report.update(measurements, status=status)
    moved = publish(folder, sweep, report, build)
    print(f"{sweep.check} {status}: {len(moved)} frames, game exit {code}. Report in {folder / sweep.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
