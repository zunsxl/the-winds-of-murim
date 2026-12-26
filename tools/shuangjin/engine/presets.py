"""PT-35: switch through all five graphics presets in the crossings city. The parent check is PT-29 (DEC-161).

  python tools/shuangjin/engine/presets.py             run the switches, validate them and board the frames
  python tools/shuangjin/engine/presets.py --low-control

Low, Medium, High, Epic, Cinematic and Low again, each at three views. The game asserts both the stored setting and the
engine's own quality level. Afterwards the last Low frames must match the first ones. Rebuild the editor after
changes to the playtest hook. Every shot needs a matching run ID, scalability level and actual occlusion settings.
The optional all-Low control measures ordinary drift over the same schedule in a separate diagnostic run.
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
# UE 5.8 BaseScalability.ini GlobalIlluminationQuality and PostProcessQuality, plus the project GI overrides
# in Config/DefaultScalability.ini. UseCitySkyOcclusion raises all three AO settings on Low in this city.
OCCLUSION_KEYS = ("r.DistanceFieldAO", "r.AOQuality", "r.AmbientOcclusionLevels", "r.Lumen.DiffuseIndirect.Allow")
OCCLUSION = {"Low": (1, 1, 1, 0), "Medium": (1, 1, -1, 1), "High": (1, 1, -1, 1),
             "Epic": (1, 2, -1, 1), "Cinematic": (1, 2, -1, 1)}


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
    return f"{sweep.check}-{index}-{sweep.order[index]}-{view}.png"


def script(sweep=PT35):
    hour, season, day, weather = capture.CONDITIONS["noon"]
    clock = {"op": "force_clock", "year": 1, "season": season, "day": day, "speed": 1, "flag": False,
             "tickInDay": round(hour * capture.TICKS_PER_HOUR)}
    steps = [{"op": "start_session"}, {"op": "toggle_hud"}, capture.layer_step("engine_messages", False), clock,
             {"op": "force_weather", "speed": weather, "flag": True}]
    for index, preset in enumerate(sweep.order):
        state = {"target": preset, "upscaler": "TSR", "renderScale": 100.0, "sharpness": 0.35}
        level = {"requestedPreset": preset, "expectedEffectivePreset": preset}
        steps += [{"op": "ui_set_graphics_preset", **state}, {"op": "wait_frames", "frames": 30},
                  {"op": "assert_graphics_state", **state, **level}]
        for view, (subject, point) in SUBJECTS.items():
            x, y, z, yaw, pitch = pose(view)
            px, py, pz = plan_to_ue(*point)
            steps += [{"op": "set_camera_pose", "x": x, "y": y, "z": z, "yaw": yaw, "pitch": pitch},
                      {"op": "wait_frames", "frames": capture.FIRST_SETTLE_FRAMES}, {"op": "wait_ready"}, clock,
                      {"op": "wait_frames", "frames": 12},
                      {"op": "probe_subject", "subjectId": subject, "x": px, "y": py, "z": pz, **level},
                      {"op": "capture_screenshot", "output": frame(index, view, sweep)}]
        steps.append({"op": "assert_graphics_state", **state, **level})
    return {"schemaVersion": 1, "id": sweep.check, "parent": CHECK if sweep.diagnostic else "PT-29",
            "kind": "Assert", "resolution": list(SIZE),
            "evidence": [sweep.report, *(frame(i, v, sweep) for i in range(len(sweep.order)) for v in SUBJECTS)],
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
        frames.append(dict(filename=path.name, frameId=meta["frameId"], view=view, preset=preset, occlusion=actual))
    if not isinstance(actual, dict):
        raise ValueError("missing occlusion settings")
    for name, expected in zip(OCCLUSION_KEYS, OCCLUSION[preset]):
        if type(actual.get(name)) is not int or actual[name] != expected:
            raise ValueError(f"expected {preset} {name}={expected}, got {actual.get(name)!r}")
    return meta["frameId"], grey.resize((960, 540), Image.BILINEAR) if preset == "Low" else None


def validate(run_id, sweep=PT35, *, measurements=None):
    """Check all 18 frames against the switch sequence, including both visits to Low."""
    from PIL import ImageChops, ImageStat

    faults = check_probes(run_id, sweep)
    first, drift_by_view, frames = {}, {}, []
    previous = -1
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
                first[view] = low
            if index != len(sweep.order) - 1 or view not in first:
                continue
            drift = ImageStat.Stat(ImageChops.difference(first[view], low)).mean[0]
            drift_by_view[view] = drift
            print(f"{view}: last Low differs from first Low by {drift:.2f} of 255")
            if drift > MAX_LOW_DRIFT and not sweep.diagnostic:
                faults.append(f"{view}: Low did not come back, difference {drift:.2f}")
    if measurements is not None:
        measurements.update(frames=frames, lowDrift=drift_by_view, diagnosticOnly=sweep.diagnostic,
                            maxLowDrift=None if sweep.diagnostic else MAX_LOW_DRIFT)
    return faults


def main(argv=()) -> int:
    from tools.shuangjin.engine.audit_evidence import BUILD_KEYS

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--low-control", action="store_true",
                        help="measure first-to-last drift with Low set at every visit, separately from PT-35")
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
    path = ROOT / f"Saved/Crossings/scripts/{sweep.stem}.json"
    plan = script(sweep)
    capture.write(path, plan)
    run_id = uuid.uuid4().hex
    for name in plan["evidence"]:
        raw = capture.HOOK_OUT / name
        raw.unlink(missing_ok=True)
        if raw.suffix == ".png":
            raw.with_suffix(".meta.json").unlink(missing_ok=True)
    # RequestQuit can exit with status zero even when an in-game graphics assertion failed.
    code = launch([capture.MAP, "-game", f"-PlaytestScript={path.relative_to(ROOT).as_posix()}", "-ForceSeed=20260101",
                   f"-PlaytestRunId={run_id}",
                   f"-MurimPlaytestIni=Saved/Playtest/crossings_{sweep.stem}.ini", "-RenderOffscreen", "-Windowed",
                   f"-ResX={SIZE[0]}", f"-ResY={SIZE[1]}", "-ForceRes", "-nosound", "-unattended", "-usefixedtimestep",
                   "-fps=30", "-Deterministic", "-devlog", "-stdout", "-FullStdOutLogOutput"],
                  log_name, {}, success="Playtest script finished: PASS")
    measurements = dict(schemaVersion=1, checkId=sweep.check, runId=run_id, build=build, exitCode=code)
    faults = validate(run_id, sweep, measurements=measurements)
    log_path = LOGS / log_name
    log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
    loaded = any(line.endswith(f"Load map complete {capture.MAP}") for line in log.splitlines())
    if not loaded or "Playtest script finished: FAIL" in log or "Playtest script finished: PASS" not in log:
        faults.append("map load or in-game assertions failed")
    if capture.build_facts() != build:
        faults.append("build changed during the preset check")
    if code or faults:
        failure = ROOT / f"Saved/Crossings/{sweep.stem}-failure-{run_id}.json"
        capture.write(failure, dict(measurements, status="FAIL", faults=faults))
        for fault in faults:
            print("FAULT", fault)
        print(f"{sweep.check} FAIL: launch status {code}. Measurements in {failure.relative_to(ROOT)}.")
        print("Raw evidence left in", capture.HOOK_OUT.relative_to(ROOT))
        return code or 1
    report = read_evidence(capture.HOOK_OUT / sweep.report, run_id, sweep)
    status = "DIAGNOSTIC" if sweep.diagnostic else "PASS"
    report.update(measurements, status=status)
    folder.mkdir(parents=True, exist_ok=True)
    moved = []
    for index, preset in enumerate(sweep.order):
        for view in SUBJECTS:
            raw = capture.HOOK_OUT / frame(index, view, sweep)
            moved.append(raw.replace(folder / raw.name))
            capture.record(moved[-1], raw.with_suffix(".meta.json"), view, "noon", preset.lower(), build)
    capture.write(folder / sweep.report, report)
    capture.sheet(moved, ROOT / f"Saved/Previews/engine/{sweep.stem}.jpg", columns=len(SUBJECTS), width=800)
    print(f"{sweep.check} {status}: {len(moved)} frames, game exit {code}. Report in {folder / sweep.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
