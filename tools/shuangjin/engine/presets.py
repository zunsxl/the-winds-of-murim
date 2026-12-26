"""PT-35: switch through all five graphics presets in the crossings city. The parent check is PT-29 (DEC-161).

  python tools/shuangjin/engine/presets.py             run the switches, validate them and board the frames

Low, Medium, High, Epic, Cinematic and Low again, each at three views. The game asserts both the stored setting and the
engine's own quality level. Afterwards the last Low frames must match the first ones. Rebuild the editor after
changes to the playtest hook. Sidecars without a matching run ID or a measured scalability level cannot pass.
"""
from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE), str(HERE.parents[2] / "tests/playtest")]
import capture  # noqa: E402
from run import LOGS, ROOT, launch, map_is_inspected  # noqa: E402
from tools.shuangjin.common.frame import ue as plan_to_ue  # noqa: E402
from views import BEACON, pose  # noqa: E402

CHECK = "PT-35"
ORDER = ("Low", "Medium", "High", "Epic", "Cinematic", "Low")
# view -> what must be in sight there: name and plan point
SUBJECTS = {"SJ-01-crown": ("ST_SJ01_Landing", (183, 388, 7.6)),
            "SJ-03-centre": ("LM_SignalTower", (*BEACON[:2], 32.0)),
            "SJ-04-hall": ("LM_MartialHall", (318, 256, 12.0))}
REPORT = f"{CHECK}-preset-parity.json"
LOG = "capture-presets.log"
OUT = capture.SHOTS / "presets"
SIZE = (1920, 1080)
MAX_LOW_DRIFT = 2.0  # mean luma difference of 255 between the first and the last Low frame


def frame(index, view):
    return f"{CHECK}-{index}-{ORDER[index]}-{view}.png"


def script():
    hour, season, day, weather = capture.CONDITIONS["noon"]
    clock = {"op": "force_clock", "year": 1, "season": season, "day": day, "speed": 1, "flag": False,
             "tickInDay": round(hour * capture.TICKS_PER_HOUR)}
    steps = [{"op": "start_session"}, {"op": "toggle_hud"}, capture.layer_step("engine_messages", False), clock,
             {"op": "force_weather", "speed": weather, "flag": True}]
    for index, preset in enumerate(ORDER):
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
                      {"op": "capture_screenshot", "output": frame(index, view)}]
        steps.append({"op": "assert_graphics_state", **state, **level})
    return {"schemaVersion": 1, "id": CHECK, "parent": "PT-29", "kind": "Assert", "resolution": list(SIZE),
            "evidence": [REPORT, *(frame(i, v) for i in range(len(ORDER)) for v in SUBJECTS)],
            "steps": [*steps, {"op": "audit_coverage", "output": REPORT}, {"op": "quit_app"}]}


def read_evidence(path, run_id):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or type(data.get("schemaVersion")) is not int or data["schemaVersion"] != 1:
        raise ValueError(f"expected a {CHECK} schema 1 record")
    if data.get("checkId") != CHECK or not run_id or data.get("runId") != run_id:
        raise ValueError("stale or missing check or run ID")
    return data


def check_probes(run_id):
    from evidence.validators import validate_pt29_effective_presets

    try:
        report = read_evidence(capture.HOOK_OUT / REPORT, run_id)
    except (OSError, ValueError) as error:
        return [f"{REPORT}: {error}"]
    records = report.get("records")
    count = len(ORDER) * len(SUBJECTS)
    if not isinstance(records, list) or len(records) != count or report.get("entryCount") != count:
        return [f"{REPORT}: expected {count} subject probes"]
    faults = validate_pt29_effective_presets(records)
    expected = ((preset, subject) for preset in ORDER for subject, _ in SUBJECTS.values())
    for index, (record, (preset, subject)) in enumerate(zip(records, expected)):
        if not isinstance(record, dict):
            continue  # Already reported by the shared PT-29 validator.
        if record.get("subjectId") != subject or any(
                record.get(key) != preset for key in ("requestedPreset", "effectivePreset", "qualityPreset")):
            faults.append(f"probe {index}: expected {subject} requested and effective on {preset}")
        # HandleProbeSubjectStep requires at least three of its four anchors in sight.
        fraction = record.get("visibleAnchorFraction")
        if record.get("obstructed") is not False or isinstance(fraction, bool) or fraction not in (0.75, 1.0):
            faults.append(f"probe {index}: {subject} visibility not confirmed on {preset}")
    return faults


def check_frame(path, view, preset, run_id):
    """Verify one hook sidecar and decode the actual PNG. Only Low needs a comparison image."""
    from PIL import Image
    from tools.shuangjin.engine.recover import check_still

    meta = read_evidence(path.with_suffix(".meta.json"), run_id)
    level = meta.get("scalabilityLevel")
    scale = meta.get("renderScalePct")
    if type(level) is not int or level != ORDER.index(preset) or scale != 100:
        raise ValueError(f"expected {preset} at 100% render scale, got level {level!r} at {scale}%")
    if (meta.get("seed") != "20260101" or meta.get("packaged") is not False
            or meta.get("captureMethod") != "offscreenViewport"):
        raise ValueError("expected the seeded offscreen editor viewport")
    if type(meta.get("frameId")) is not int or meta["frameId"] < 0:
        raise ValueError("missing or invalid frame ID")
    grey = check_still(path, meta, CHECK, view, "noon", preset, *SIZE)
    return meta["frameId"], grey.resize((960, 540), Image.BILINEAR) if preset == "Low" else None


def validate(run_id):
    """Check all 18 frames against the switch sequence, including both visits to Low."""
    from PIL import ImageChops, ImageStat

    faults = check_probes(run_id)
    first = {}
    previous = -1
    for index, preset in enumerate(ORDER):
        for view in SUBJECTS:
            path = capture.HOOK_OUT / frame(index, view)
            try:
                frame_id, low = check_frame(path, view, preset, run_id)
            except (OSError, ValueError) as error:
                faults.append(f"{path.name}: {error}")
                continue
            if frame_id <= previous:
                faults.append(f"{path.name}: repeated or out-of-order frame {frame_id} after {previous}")
            previous = frame_id
            if index == 0:
                first[view] = low
            if index != len(ORDER) - 1 or view not in first:
                continue
            drift = ImageStat.Stat(ImageChops.difference(first[view], low)).mean[0]
            print(f"{view}: last Low differs from first Low by {drift:.2f} of 255")
            if drift > MAX_LOW_DRIFT:
                faults.append(f"{view}: Low did not come back, difference {drift:.2f}")
    return faults


def main() -> int:
    if not map_is_inspected():
        print("refusing to run: the map has not passed run.py inspect")
        return 1
    build = capture.build_facts()
    keys = ("commit", "mapSha256", "gameModuleSha256", "atmosphereSha256")
    if not all(build.get(key) for key in keys):
        print("refusing to run: missing build, map, module or atmosphere identity")
        return 1
    path = ROOT / "Saved/Crossings/scripts/presets.json"
    plan = script()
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
                   "-MurimPlaytestIni=Saved/Playtest/crossings_presets.ini", "-RenderOffscreen", "-Windowed",
                   f"-ResX={SIZE[0]}", f"-ResY={SIZE[1]}", "-ForceRes", "-nosound", "-unattended", "-usefixedtimestep",
                   "-fps=30", "-Deterministic", "-devlog", "-stdout", "-FullStdOutLogOutput"],
                  LOG, {}, success="Playtest script finished: PASS")
    faults = validate(run_id)
    log = (LOGS / LOG).read_text(encoding="utf-8", errors="replace") if (LOGS / LOG).is_file() else ""
    loaded = any(line.endswith(f"Load map complete {capture.MAP}") for line in log.splitlines())
    if not loaded or "Playtest script finished: FAIL" in log:
        faults.append("map load or in-game assertions failed")
    if capture.build_facts() != build:
        faults.append("build changed during the preset check")
    if code or faults:
        for fault in faults:
            print("FAULT", fault)
        print(f"{CHECK} FAIL: launch status {code}. Raw evidence left in {capture.HOOK_OUT.relative_to(ROOT)}")
        return code or 1
    OUT.mkdir(parents=True, exist_ok=True)
    moved = []
    for index in range(len(ORDER)):
        for view in SUBJECTS:
            raw = capture.HOOK_OUT / frame(index, view)
            moved.append(raw.replace(OUT / raw.name))
            capture.record(moved[-1], raw.with_suffix(".meta.json"), view, "noon", ORDER[index].lower(), build)
    (capture.HOOK_OUT / REPORT).replace(OUT / REPORT)
    capture.sheet(moved, ROOT / "Saved/Previews/engine/presets.jpg", columns=len(SUBJECTS), width=800)
    print(f"{CHECK} PASS: {len(moved)} frames, game exit {code}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
