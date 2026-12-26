"""PT-35: switch through all five graphics presets in the crossings city. The parent check is PT-29 (DEC-161).

  python tools/shuangjin/engine/presets.py             run the switches, validate them and board the frames

Low, Medium, High, Epic, Cinematic and Low again, each at three views. The game asserts both the stored setting and the
engine's own quality level. Afterwards the last Low frames must match the first ones.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE), str(HERE.parents[2] / "tests/playtest")]
import capture  # noqa: E402
from run import ROOT, launch, map_is_inspected  # noqa: E402
from tools.shuangjin.common.frame import ue as plan_to_ue  # noqa: E402
from views import BEACON, pose  # noqa: E402

CHECK = "PT-35"
ORDER = ("Low", "Medium", "High", "Epic", "Cinematic", "Low")
# view -> what must be in sight there: name and plan point
SUBJECTS = {"SJ-01-crown": ("ST_SJ01_Landing", (183, 388, 7.6)),
            "SJ-03-centre": ("LM_SignalTower", (*BEACON[:2], 32.0)),
            "SJ-04-hall": ("LM_MartialHall", (318, 256, 12.0))}
REPORT = f"{CHECK}-preset-parity.json"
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


def validate():
    """Every request reached the engine, every subject was in sight, and Low came back as it was."""
    import numpy as np
    from PIL import Image
    from evidence.validators import validate_pt29_effective_presets
    report = capture.HOOK_OUT / REPORT
    if not report.is_file():
        return [f"{REPORT} was not written"]
    records = json.loads(report.read_text(encoding="utf-8-sig"))["records"]
    faults = validate_pt29_effective_presets(records)
    if [r["requestedPreset"] for r in records] != [p for p in ORDER for _ in SUBJECTS]:
        faults.append(f"expected {len(ORDER) * len(SUBJECTS)} probes in order, got {len(records)}")
    faults += [f"{r['subjectId']} hidden on {r['effectivePreset']}" for r in records if r["obstructed"]]
    luma = lambda path: np.asarray(Image.open(path).convert("L").resize((960, 540), Image.BILINEAR), float)  # noqa: E731
    for view in SUBJECTS:
        pair = [capture.HOOK_OUT / frame(i, view) for i in (0, len(ORDER) - 1)]
        if not all(p.is_file() for p in pair):
            faults.append(f"{view}: a Low frame is missing")
            continue
        drift = float(np.abs(luma(pair[0]) - luma(pair[1])).mean())
        print(f"{view}: last Low differs from first Low by {drift:.2f} of 255")
        if drift > MAX_LOW_DRIFT:
            faults.append(f"{view}: Low did not come back, difference {drift:.2f}")
    return faults


def main() -> int:
    if not map_is_inspected():
        print("refusing to run: the map has not passed run.py inspect")
        return 1
    path = ROOT / "Saved/Crossings/scripts/presets.json"
    capture.write(path, script())
    for name in script()["evidence"]:
        (capture.HOOK_OUT / name).unlink(missing_ok=True)
    code = launch([capture.MAP, "-game", f"-PlaytestScript={path.relative_to(ROOT).as_posix()}", "-ForceSeed=20260101",
                   "-MurimPlaytestIni=Saved/Playtest/crossings_presets.ini", "-RenderOffscreen", "-Windowed",
                   f"-ResX={SIZE[0]}", f"-ResY={SIZE[1]}", "-ForceRes", "-nosound", "-unattended", "-usefixedtimestep",
                   "-fps=30", "-Deterministic", "-devlog", "-stdout", "-FullStdOutLogOutput"], "capture-presets.log", {})
    faults = validate()
    OUT.mkdir(parents=True, exist_ok=True)
    moved, build = [], capture.build_facts()
    for index in range(len(ORDER)):
        for view in SUBJECTS:
            raw = capture.HOOK_OUT / frame(index, view)
            if raw.is_file():
                moved.append(raw.replace(OUT / raw.name))
                capture.record(moved[-1], raw.with_suffix(".meta.json"), view, "noon", ORDER[index].lower(), build)
    report = capture.HOOK_OUT / REPORT
    if report.is_file():
        report.replace(OUT / REPORT)
    if moved:
        capture.sheet(moved, ROOT / "Saved/Previews/engine/presets.jpg", columns=len(SUBJECTS), width=800)
    for fault in faults:
        print("FAULT", fault)
    print(f"{CHECK} {'FAIL' if faults or code else 'PASS'}: {len(moved)} frames, game exit {code}")
    return code or bool(faults)


if __name__ == "__main__":
    raise SystemExit(main())
