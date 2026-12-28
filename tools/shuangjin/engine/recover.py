"""Audit an interrupted round.py still batch without moving or relabelling its evidence.

By default read the most recent full still batch from Saved. To archive a run,
preserve Saved/Crossings/{build.json,scripts/,logs/capture-<preset>.log} and the
flat hook files from Saved/PlaytestCaptures as raw/. Keep original modification
times. Earlier camera sets and runs missing city input hashes, a build snapshot or a run ID are diagnostics only.

  python tools/shuangjin/engine/recover.py --source Saved/Crossings/paused --preset epic
  Add --output NEW_DIRECTORY to copy intact pairs and write an audit index.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture  # noqa: E402
from run import ERROR_MARKS  # noqa: E402
from views import BASE_VIEWS  # noqa: E402


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_new(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(data, out, indent=2)
        out.write("\n")


def check_batch(source, preset):
    """Use the generator's exact camera, door, weather, preset and settle steps."""
    scripts = source / "scripts"
    batch = scripts / "batch.json"
    paths = []
    # Match the entire set, never a per-script mix or an arbitrary subset.
    candidates = [tuple(capture.VIEWS), BASE_VIEWS]
    for index, condition in enumerate(capture.CHECKS.values()):
        name = f"run_{index}.json"
        paths.append(f"Saved/Crossings/scripts/{name}")
        actual = read(scripts / name)
        candidates = [views for views in candidates
                      if actual == capture.script(f"XC-run-{index}", views, [condition], preset)]
        require(candidates, f"{name} differs from capture.py")
    require(read(batch) == {"schemaVersion": 1, "scripts": paths}, "wrong batch order")
    log_path = source / f"capture-{preset}.log"
    if not log_path.is_file():
        log_path = source / "logs" / log_path.name
    require(log_path.stat().st_mtime_ns >= batch.stat().st_mtime_ns, "stale launch log")
    log = log_path.read_text(encoding="utf-8", errors="replace")
    _, width, height = capture.PRESETS[preset]
    prefix = (f"LogInit: Command Line: {capture.MAP} -game -PlaytestBatch=Saved/Crossings/scripts/batch.json "
              f"-ForceSeed=20260101 -MurimPlaytestIni=Saved/Playtest/crossings_{preset}.ini -RenderOffscreen")
    middle = f" -Windowed -ResX={width} -ResY={height} -ForceRes -nosound"
    suffix = " -unattended -usefixedtimestep -fps=30 -Deterministic -devlog -stdout -FullStdOutLogOutput"
    lines = [line for line in log.splitlines() if line.startswith("LogInit: Command Line:")]
    require(len(lines) == 1 and f"Load map complete {capture.MAP}" in log, "wrong launch or map")
    launch = re.fullmatch(
        re.escape(prefix) + r"(?: -MurimNoCursorWarp)?" + re.escape(middle) + r"(?: -nosplash)?"
        + re.escape(suffix) + r"(?: -PlaytestRunId=([a-f0-9]{32}))?",
        lines[0],
    )
    require(launch, "unexpected launch arguments")
    require(not any(mark in log for mark in (*ERROR_MARKS, "Playtest script finished: FAIL")), "run error")
    return candidates[0], batch.stat().st_mtime_ns, log_path.stat().st_mtime_ns, launch.group(1)


def check_still(png, game, check_id, view, condition, label, width, height, *, editor_run=None):
    """Check a standard PT-31–35 hook image and sidecar. Return native luma for PT-35."""
    from PIL import Image, ImageStat

    expected = {"schemaVersion": 1, "filename": png.name, "checkId": check_id,
                "effectivePreset": label, "graphicsQualityPreset": label, "activeUpscalerRenderer": "TSR",
                "screenPercentageActual": 100}
    require(isinstance(game, dict), "expected a sidecar object")
    if editor_run is not None:
        expected.update(runId=editor_run, seed="20260101", captureMethod="offscreenViewport",
                        renderScalePct=100, scalabilityLevel=3 if label == "Epic" else 0)
        require(game.get("packaged") is False, "expected editor capture")
        require(type(game.get("frameId")) is int and game["frameId"] >= 0, "invalid frame ID")
    for key in ("expected", "observedViewport", "observedBackbuffer"):
        expected.update({key + "Width": width, key + "Height": height})
    for key, value in expected.items():
        require(game.get(key) == value, f"unexpected {key}")
    require(game.get("lensBlocked") is False, "clear lens not confirmed")

    def number(data, key):
        value = data.get(key) if isinstance(data, dict) else None
        require(type(value) in (int, float) and math.isfinite(value), f"invalid {key}")
        return value

    camera = game.get("cameraPose")
    x, y, z, yaw, pitch = capture.pose(view)
    for key, value in zip(("eyeXCm", "eyeYCm", "eyeZCm", "pitchDeg", "fovDeg"), (x, y, z, pitch, 75)):
        require(abs(number(camera, key) - value) < 0.01, f"wrong {key}")
    require(abs(math.remainder(number(camera, "yawDeg") - yaw, 360)) < 0.01, "wrong yaw")
    hour, season, day, weather = capture.CONDITIONS[condition.partition("-")[0]]
    clock, sky = game.get("clock"), game.get("weather")
    # The clock runs during the final 12-frame wait after force_clock.
    ticks = number(clock, "tickInDay") - round(hour * capture.TICKS_PER_HOUR)
    require((clock.get("year"), clock.get("season"), clock.get("day")) == (1, season, day)
            and type(ticks) is int and 0 <= ticks <= capture.CLOCK_TOLERANCE_TICKS, "wrong clock")
    state = {capture.CLEAR: "Clear", capture.MIST: "OvercastMist", capture.RAIN: "Rain", capture.SNOW: "Snow"}
    require(isinstance(sky, dict) and sky.get("state") == state[weather]
            and number(sky, "rain") == int(weather == capture.RAIN)
            and number(sky, "snow") == int(weather == capture.SNOW)
            and number(sky, "blendAlpha") == 1
            and all(sky.get(key, state[weather]) == state[weather] for key in ("currentState", "targetState")),
            f"wrong weather, asked for {state[weather]}")
    for key in ("ev100", "sunSimDeg", "sunRenderedDeg", "sunLux", "wetness", "puddle"):
        number(game, key)
    try:
        with Image.open(png, formats=["PNG"]) as image:
            require(image.size == (width, height), "wrong native size")
            image.verify()
        with Image.open(png, formats=["PNG"]) as image:
            grey = image.convert("L")
    except (SyntaxError, Image.DecompressionBombError) as error:
        raise ValueError("invalid PNG") from error
    require(ImageStat.Stat(grey).mean[0] >= 2.0, "black frame")
    return grey


def audit(source, preset, output=None):
    raw = source / "raw" if source else capture.HOOK_OUT
    source = source or capture.ROOT / "Saved/Crossings"
    require(raw.is_dir(), "missing raw capture folder")
    views, started, logged, run_id = check_batch(source, preset)
    snapshot = source / "build.json"
    build = None
    if snapshot.exists():
        build = read(snapshot)
        require(isinstance(build, dict), "invalid build snapshot")
        keys = ("commit", "mapSha256", "gameModuleSha256", "atmosphereSha256")
        current = capture.build_facts().copy()
        if "cityInputsSha256" not in build:
            # Legacy batches remain readable. Never attribute today's assets to an older run.
            current.pop("cityInputsSha256", None)
        # capture.py writes the manifest after the scripts and before launching.
        require(started <= snapshot.stat().st_mtime_ns <= logged and capture.map_is_inspected()
                and build == current and all(build.get(k) for k in keys), "stale or mismatched build")
        started = snapshot.stat().st_mtime_ns
    if output:
        output.mkdir(parents=True, exist_ok=False)
    pairs, missing, rejected = {}, [], {}
    for index, condition in enumerate(capture.CHECKS.values()):
        for view in views:
            name = capture.shot_name(view, condition, preset)
            png = raw / name
            meta = png.with_suffix(".meta.json")
            if not png.is_file():
                missing.append(name)
                continue
            try:
                require(meta.is_file(), "missing metadata")
                times = (png.stat().st_mtime_ns, meta.stat().st_mtime_ns)
                require(min(times) >= started and max(times) - min(times) < 1_000_000_000, "stale image or sidecar")
                check_still(png, read(meta), f"XC-run-{index}", view, condition, *capture.PRESETS[preset],
                            editor_run=run_id)
            except (OSError, ValueError) as error:
                rejected[name] = str(error)
                continue
            pairs[name] = {"sha256": capture.digest(png), "metaSha256": capture.digest(meta)}
            if output:
                for path in (png, meta):
                    shutil.copy2(path, output / path.name)
    diagnostic = not (build and build.get("cityInputsSha256")) or run_id is None or views != tuple(capture.VIEWS)
    report = {"method": "editor-game-offscreen", "build": build, "viewsPerCondition": len(views), "runId": run_id,
              "diagnosticOnly": diagnostic,
              "pairs": pairs, "missing": missing, "rejected": rejected}
    if output:
        write_new(output / "index.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, help="archived run directory, default is the current run")
    parser.add_argument("--preset", choices=capture.PRESETS, default="epic")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = audit(args.source, args.preset, args.output)
    except (OSError, TypeError, ValueError) as error:
        parser.error(str(error))
    print(f"{len(result['pairs'])} intact pairs, {len(result['missing'])} missing, {len(result['rejected'])} rejected")
    for name, reason in result["rejected"].items():
        print(name, reason)
    if result["diagnosticOnly"]:
        print("Earlier camera set, missing run ID or incomplete build snapshot. Diagnostic only. Recapture for review.")
        return 2
    return int(bool(result["missing"] or result["rejected"]))


if __name__ == "__main__":
    raise SystemExit(main())
