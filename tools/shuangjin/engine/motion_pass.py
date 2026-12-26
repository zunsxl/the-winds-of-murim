"""Continuous native-size inspection walks. These are offscreen diagnostics, never Stage C.

  python tools/shuangjin/engine/motion_pass.py --dry-run
  python tools/shuangjin/engine/motion_pass.py --preset low --routes gate,axis,hall
  python tools/shuangjin/engine/motion_pass.py --stage-a --dry-run
  python tools/shuangjin/engine/motion_pass.py --stage-a --async-png
  python tools/shuangjin/engine/motion_pass.py --routes hall --condition noon-nohaze --fixed-ev 0 --neutral
  python tools/shuangjin/engine/motion_pass.py --routes water --condition rain        port and Home Valley water

Each take gets a fresh process, a unique run ID and an evidence folder under
Saved/PlaytestCaptures/crossings/motion. Keep all PNGs, sidecars and UE traces.
The hook writes to Saved/PlaytestCaptures first. Interrupted takes stay there.
Walks keep time moving. Exposure adapts unless --fixed-ev is given.

--async-png compresses up to four frames on worker threads. The pictures use
the same encoder and level. The engine still writes each PNG before its sidecar
and in order, and a missing or failed frame fails the take without a clip.

Stage A repeats the SJ-03 lateral return and the short SJ-02 gate turn at
dry noon with haze off, then on. Both use the form stills' neutral override
and EV100 0. Override --routes to include the hall or full street. Fixed or
neutral walks go under motion/diagnostics. The manifest records the actual
view settings and measured EV100 on every frame. Review stills separately
for the scale figure and use capture.py for frozen lamp comparisons.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture  # noqa: E402
from tools.shuangjin.engine import audit_evidence as audit  # noqa: E402
from views import HALL_DOORS, WALK, pose  # noqa: E402

FPS = capture.CLIP_FPS
SEED = 20260101
WALK_SPEED = 160  # cm/s. UE clamps anything below 150.
REACH_CM = 45  # MurimPlaytestHookSubsystem::AdvanceContinuousRecordingAndRoute
ROUTES = {"gate": "noon", "axis": "rain", "hall": "rain", "street": "noon", "ridge": "rain"}


# Water beside water (DEC-115). The port channel from the skiff line at SJ-01-arch, and the Home Valley river where it
# enters its pool. Each place has a camera that stands for 12 s and one that travels 12 s with the same bearing.
# These are taken only when named, never by `all`.
WATER = {"port-still": "noon", "port-moving": "noon", "valley-still": "noon", "valley-moving": "noon"}
STILL_FRAMES = 12 * FPS
VALLEY_MAP = "/Game/Maps/L_HomeValley"
# Home Valley metres, x north and y east as in ArtSource/Terrain/HomeValley.vars.json. The south bank lies 4.6 to
# 5.1 m high on this line and the water at 4.04 m. The eye keeps one height, 1.4 to 1.9 m above the bank.
VALLEY_PATH = ((-225, 111.5, 6.45), (-240, 124.5, 6.45))
VALLEY_AIM = (-262, 150, 4.04)


def water_route(name):
    if name.startswith("port"):
        start = pose("SJ-01-arch")
        angle = math.radians(start[3])
        end = tuple(round(v, 1) for v in (start[0] + 1930 * math.cos(angle), start[1] + 1930 * math.sin(angle), start[2]))
    else:
        first, last = ([v * 100 for v in p] for p in VALLEY_PATH)
        dx, dy, dz = (100 * a - b for a, b in zip(VALLEY_AIM, last))
        yaw, pitch = math.degrees(math.atan2(dy, dx)), math.degrees(math.atan2(dz, math.hypot(dx, dy)))
        start = (*first, round(yaw, 3), round(pitch, 3))
        end = tuple(last)
        if name.endswith("still"):
            start = (*last, *start[3:])
    return start, True, [] if name.endswith("still") else [[end]]


def world_of(name):
    return VALLEY_MAP if name.startswith("valley") else capture.MAP


def valley_digest():
    """The Home Valley map is outside the city's build hash. Its actors live in one file each."""
    folder = capture.ROOT / "Content"
    files = [folder / "Maps/L_HomeValley.umap"]
    for part in ("Maps/L_HomeValley", "__ExternalActors__/Maps/L_HomeValley", "__ExternalObjects__/Maps/L_HomeValley"):
        files += sorted(p for p in (folder / part).rglob("*") if p.is_file())
    return capture.hashlib.sha256("".join(capture.digest(p) for p in files).encode()).hexdigest()


def turnaround(anchor):
    """Three tangent arcs on the flat floor, returning along the same line facing west.

    In the hall the reserved training space runs to E316. From E311 this
    1.25 m radius turn reaches E314.42. At the gate it stays east of E282.
    set_camera_pose would mark a camera cut and discard temporal history.
    """
    x, y, z = anchor
    heading = 0
    points = []
    for sweep in (-60, 300, -60):
        radius = math.copysign(125, sweep)
        for _ in range(abs(sweep) // 3):
            angle = heading + math.radians(math.copysign(3, sweep))
            x += radius * (math.sin(angle) - math.sin(heading))
            y += radius * (math.cos(heading) - math.cos(angle))
            points.append((x, y, z))
            heading = angle
    # Ease out onto the westbound line before the next long chord.
    return points + [(x - i * 6.5, y, z) for i in range(1, 14)]


def route(name):
    """Return the initial pose, whether UE should hold facing, and uninterrupted legs."""
    if name in WATER:
        return water_route(name)
    if name == "axis":
        # Follow the actual tower sightline, not a west-facing walk past the tower.
        first = pose("SJ-03-centre")
        mid, west = pose("SJ-03-mid")[:3], pose("SJ-03-west")[:3]
        return first, True, [[mid], [west], [mid, first[:3]]]
    if name == "ridge":
        x, y, z, yaw, pitch = pose("SJ-05-ridge")
        angle = math.radians(yaw)
        dx, dy = -200 * math.sin(angle), 200 * math.cos(angle)
        first = x - dx, y - dy, z, yaw, pitch
        return first, True, [[(x + dx, y + dy, z)], [first[:3]]]
    if name == "hall":
        points = (*capture.HALL[:-1], (311, 259, 10.9))
    else:
        points = (*(WALK if name == "street" else WALK[2:]), (282, 259, 10))
    corners = capture.smooth_walk(points)
    path = [corners[0]]
    for a, b in zip(corners, corners[1:]):
        # The hook points at the next waypoint. Subdivide short chords to
        # avoid a visible 14 degree jump when steering through the gate.
        count = 5 if math.dist(a, b) < 180 else 1
        for i in range(1, count + 1):
            path.append(tuple(u + (v - u) * i / count for u, v in zip(a, b)))
    x, y, z = path[0]
    yaw = math.degrees(math.atan2(path[1][1] - y, path[1][0] - x))
    return (x, y, z, yaw, 0), False, [path[1:], turnaround(path[-1]), path[-2::-1]]


def script(name, preset, condition, stem, *, extra=()):
    first, hold_facing, legs = route(name)
    # With no stills the common setup emits clock, weather and an optional
    # apply/restore pair. Keep the control active throughout the recording.
    clock, weather, *layers = capture.steps_for([], condition, preset)
    # Use identical measure-mode setup on both presets. Capture mode forces Epic.
    result = capture.script(stem, [], [], preset)
    result["kind"] = "Measure"
    result["condition"] = condition
    if extra:
        result["viewFlags"] = list(extra)
    if name in WATER:
        result["map"] = world_of(name)
    steps = result["steps"]
    steps.pop()  # quit_app
    if name == "hall":
        steps += capture.use_doors(HALL_DOORS)
        steps += [{"op": "assert_state", "target": "door_fully_open", "output": leaf, "flag": True}
                  for leaf in ("D4-02_Door_01", "D4-02_Door_02")]
    x, y, z, yaw, pitch = first
    steps += [clock, weather, *layers[:1],
              {"op": "set_camera_pose", "x": x, "y": y, "z": z, "yaw": yaw, "pitch": pitch},
              {"op": "wait_frames", "frames": capture.FIRST_SETTLE_FRAMES}, {"op": "wait_ready"}, clock,
              {"op": "wait_frames", "frames": 12}]
    opening = FPS if legs else STILL_FRAMES
    record = {"op": "record_begin", "clipStem": stem, "fps": FPS, "maxFrames": opening}
    steps += [record, {"op": "wait_frames", "frames": opening}]
    result["evidence"] = [f"{stem}.clip.json"]
    start = first[:3]
    for index, leg in enumerate(legs):
        if hold_facing or index == len(legs) - 1:
            # The hook stops within 45 cm. Aim half a step short of that
            # much further ahead so the held pose lands on the survey mark.
            a, b = (leg[-2] if len(leg) > 1 else start), leg[-1]
            ratio = (REACH_CM - WALK_SPEED / FPS / 2) / math.dist(a, b)
            leg.append(tuple(v + (v - u) * ratio for u, v in zip(a, b)))
        length = sum(math.dist(a, b) for a, b in zip([start, *leg], leg))
        budget = math.ceil(length * FPS / WALK_SPEED) + 2 * FPS
        trace = f"{stem}-{index}.json"
        if len(leg) > 256:
            raise ValueError("UE truncates a leg after 256 waypoints")
        steps += [{"op": "follow_route", "routeId": f"{name}-{index}", "output": trace,
                   "flag": hold_facing, "stepSpeedCmPerSec": WALK_SPEED, "maxFrames": budget,
                   "waypointsCm": [[round(v, 2) for v in p] for p in leg]},
                  {"op": "wait_frames", "frames": FPS}]
        result["evidence"].append(trace)
        record["maxFrames"] += budget + FPS
        start = leg[-1]
    if record["maxFrames"] > 7200:
        raise ValueError("UE truncates a recording after 7200 frames")
    steps += [{"op": "record_end", "clipStem": stem}, *layers[1:], {"op": "quit_app"}]
    return result


def read(path):
    return audit.read_json(path.read_bytes())


def check(ok, message):
    if not ok:
        raise ValueError(message)


def timeline(folder, plan, preset):
    """Match each recorded frame to a hold or a real engine route sample."""
    stem = plan["id"]
    clip = read(folder / plan["evidence"][0])
    label, width, height = capture.PRESETS[preset]
    check(clip["runId"] == clip["clipStem"] == stem and clip["fps"] == FPS, "wrong clip or speed")
    check(clip["qualityPreset"] == label and (clip["backbufferWidth"], clip["backbufferHeight"]) == (width, height),
          "wrong clip preset or resolution")
    poses = []
    current = None
    recording = False
    for step in plan["steps"]:
        op = step["op"]
        if op == "set_camera_pose":
            current = ([step[k] for k in ("x", "y", "z")], step["yaw"], step["pitch"])
        if op == "record_begin":
            recording = True
        if op == "record_end":
            break
        if recording and op == "wait_frames":
            poses.extend([current] * step["frames"])
        if op == "follow_route":
            trace = read(folder / step["output"])
            samples = trace["samples"]
            check(trace["runId"] == stem and trace["routeId"] == step["routeId"] and trace["completed"] is True
                  and samples and len(samples) == trace["sampleCount"], f"{step['routeId']} incomplete")
            for i, sample in enumerate(samples):
                check(sample["frameIndex"] == i and not sample["blockingHit"], f"{step['routeId']} blocked at {i}")
                current = (sample["posCm"], audit.number(sample, "yawDeg"), audit.number(sample, "pitchDeg"))
                poses.append(current)
            check(math.dist(current[0], step["waypointsCm"][-1]) <= REACH_CM, f"{step['routeId']} missed endpoint")
    check(clip["frameCount"] == len(clip["frames"]) == len(poses), "truncated recording")
    for i, frame in enumerate(clip["frames"]):
        check(frame["frameIndex"] == i and math.isclose(frame["ptsSec"], i / FPS), f"wrong frame time at {i}")
    return list(zip(poses, clip["frames"]))


def check_environment(meta, condition, frame, *, extra=(), valley=False):
    base, _, control = condition.partition("-")
    hour, season, day, weather = capture.CONDITIONS[base]
    clock = meta["clock"]
    # The long night walk can reach day 4. Compare to the time the hook
    # actually requested each frame, allowing a tick for the callback.
    day_ticks = 24 * capture.TICKS_PER_HOUR
    elapsed = (clock["day"] - day) * day_ticks + clock["tickInDay"] - round(hour * capture.TICKS_PER_HOUR)
    check(clock["year"] == 1 and clock["season"] == season and not clock["paused"] and not frame["paused"]
          and 0 <= elapsed <= frame["frameIndex"] + 16
          and (clock["tickInDay"] - frame["tickInDay"]) % day_ticks <= 1, "clock disagrees with clip")
    audit.check_sky(meta, weather, control)
    if valley:  # It has no hall lamp to measure. Sun, exposure and every shared switch are still checked.
        flags = {k: v for k, v in meta["overrides"].items() if k not in audit.LAMP_FIELDS}
        meta = dict(meta, overrides=flags)
    return audit.check_light(meta, control, extra=extra)


def check_camera(meta, expected, index):
    """The inspection ghost has a centered mount. The viewport reads the camera manager's cached eye."""
    camera = meta["cameraPose"]
    location, yaw, pitch = expected
    check(meta["actorPose"]["kind"] == "ghostCamera" and meta["shoulderDistanceCm"] is None
          and camera["fovDeg"] == 75, f"wrong inspection camera at {index}")
    for prefix in ("pos", "eye"):
        point = [audit.number(camera, f"{prefix}{axis}Cm") for axis in "XYZ"]
        check(math.dist(point, location) < 1, f"{prefix} drift at {index}")
    for key, angle in (("yawDeg", yaw), ("pitchDeg", pitch), ("eyeYawDeg", yaw),
                       ("eyePitchDeg", pitch), ("eyeRollDeg", 0)):
        check(abs(math.remainder(audit.number(camera, key) - angle, 360)) < 0.01, f"{key} drift at {index}")


def check_frame(folder, stem, preset, condition, expected, frame, *, extra=(), valley=False):
    index = frame["frameIndex"]
    png = folder / f"frame_{index:06d}.png"
    sidecar = png.with_suffix(".meta.json")
    meta = read(sidecar)
    label, width, height = capture.PRESETS[preset]
    check(meta["runId"] == meta["checkId"] == stem and meta["filename"] == png.name
          and meta["frameIndex"] == index and type(meta["frameId"]) is int and meta["frameId"] >= 0
          and meta["seed"] == str(SEED), f"foreign frame {index}")
    check(meta["graphicsQualityPreset"] == meta["effectivePreset"] == label
          and meta["scalabilityLevel"] == (3 if preset == "epic" else 0)
          and meta["screenPercentageActual"] == meta["renderScalePct"] == 100
          and (meta["observedViewportWidth"], meta["observedViewportHeight"]) == (width, height)
          and (meta["observedBackbufferWidth"], meta["observedBackbufferHeight"]) == (width, height)
          and meta["packaged"] is False and meta["captureMethod"] == "offscreenViewport",
          f"wrong render settings at {index}")
    check_camera(meta, expected, index)
    check(meta["lensBlocked"] is False, f"blocked lens at {index}")
    family = check_environment(meta, condition, frame, extra=extra, valley=valley)
    with Image.open(png) as image:
        check(image.format == "PNG" and image.size == (width, height), f"invalid native image {index}")
        luma = image.convert("L")
        check(ImageStat.Stat(luma).mean[0] >= 2.0, f"black motion frame {index}")
        lo, hi = luma.getextrema()
        check(lo != hi, f"uniform motion frame {index}")
    return {"frameId": meta["frameId"], "file": png.name, "sha256": capture.digest(png),
            "metadataSha256": capture.digest(sidecar), "ev100": meta["ev100"], "diagnostics": family}


def verify(folder, plan, preset):
    samples = timeline(folder, plan, preset)
    stem = plan["id"]
    frames = folder / f"{stem}_frames"
    check(len(list(frames.glob("*.png"))) == len(list(frames.glob("*.meta.json"))) == len(samples),
          "missing or extra frames or sidecars")

    def inspect(sample):
        return check_frame(frames, stem, preset, plan["condition"], *sample, extra=plan.get("viewFlags", ()),
                           valley=plan.get("map") == VALLEY_MAP)

    with ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(inspect, samples))
    check(all(a["frameId"] < b["frameId"] for a, b in zip(records, records[1:])), "nonmonotonic game frames")
    return records


def take(name, preset, condition, dry_run, *, extra=(), async_png=False):
    encoding = ["-PlaytestAsyncPng"] if async_png else []
    prefix = "XMD" if extra else "XM"
    stem = f"{prefix}-{name}-{preset}-{uuid.uuid4().hex[:12]}"
    plan = script(name, preset, condition, stem, extra=extra)
    width, height = plan["resolution"]
    cap = next(s["maxFrames"] for s in plan["steps"] if s["op"] == "record_begin")
    estimate = width * height * 4 * cap
    print(f"{name} {condition} {preset} {width}x{height}, up to {cap} frames ({estimate / 2**30:.1f} GiB raw)",
          *encoding, *extra, flush=True)
    if dry_run:
        return
    check(capture.map_is_inspected(), "map inspection missing or stale")
    check(shutil.disk_usage(capture.ROOT).free > estimate, "insufficient space for native frames")
    build = capture.build_facts()
    check(all(build.get(k) for k in audit.BUILD_KEYS), "missing build provenance")
    folder = capture.SHOTS / "motion"
    if extra:
        folder /= "diagnostics"
    folder /= stem
    folder.mkdir(parents=True)
    path = folder / "script.json"
    capture.write(path, plan)
    world = world_of(name)
    args = [world, "-game", f"-PlaytestScript={path.relative_to(capture.ROOT).as_posix()}",
            f"-PlaytestRunId={stem}", "-PlaytestFrameMetadata", f"-ForceSeed={SEED}",
            f"-MurimPlaytestIni=Saved/Playtest/{stem}.ini", "-RenderOffscreen", "-Windowed",
            f"-ResX={width}", f"-ResY={height}", "-ForceRes", "-nosound", "-unattended", "-usefixedtimestep",
            f"-fps={FPS}", "-Deterministic", "-devlog", "-stdout", "-FullStdOutLogOutput", *encoding, *extra]
    valley = {"valleySha256": valley_digest()} if world == VALLEY_MAP else {}
    capture.write(folder / "session.json", {"schemaVersion": 1, "runId": stem, "route": name, "preset": preset, **valley,
                  "condition": condition, "diagnostic": True, "build": build, "arguments": args,
                  "scriptSha256": capture.digest(path)})
    print(folder.relative_to(capture.ROOT), flush=True)
    code = capture.launch(args, stem + ".log", {}, success="Playtest script finished: PASS")
    check(code == 0, f"UE failed for {stem}")
    if name in WATER:
        log = (capture.ROOT / f"Saved/Crossings/logs/{stem}.log").read_text(encoding="utf-8", errors="replace")
        check(f"Load map complete {world}" in log, f"wrong map for {stem}")
        check(not valley or valley["valleySha256"] == valley_digest(), "Home Valley changed during capture")
    for item in [*plan["evidence"], f"{stem}_frames"]:
        (capture.HOOK_OUT / item).rename(folder / item)
    latest = capture.build_facts()
    check(all(build[k] == latest[k] for k in build if k != "dirty"), "build changed during capture")
    frames = verify(folder, plan, preset)
    hashes = {f: capture.digest(folder / f) for f in ["session.json", *plan["evidence"]]}
    with (folder / "manifest.json").open("x", encoding="utf-8") as out:
        json.dump({"schemaVersion": 1, "runId": stem, "route": name, "preset": preset, "condition": condition,
                   "viewFlags": list(extra), "sha256": hashes, "frames": frames}, out, indent=1, allow_nan=False)
    print(f"Verified {len(frames)} native frames and sidecars for {stem}. Visual review pending.", flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--preset", choices=[*capture.PRESETS, "both"], default="both")
    parser.add_argument("--routes", help="all, water or comma-separated " + ", ".join([*ROUTES, *WATER]))
    parser.add_argument("--condition", help="override route defaults, e.g. dawn, rain, noon-nohaze or rain-nolamps")
    parser.add_argument("--fixed-ev", type=float, help="hold EV100 between -10 and 20 and disable local exposure")
    parser.add_argument("--neutral", action="store_true", help="apply the neutral lighting-only viewport override")
    parser.add_argument("--stage-a", action="store_true", help="pair neutral noon-nohaze and noon at EV100 0 on axis,gate")
    parser.add_argument("--async-png", action="store_true", help="encode up to four native PNG frames concurrently")
    parser.add_argument("--dry-run", action="store_true", help="estimate frame and storage limits without launching UE")
    args = parser.parse_args(argv)
    if args.stage_a:
        if args.condition is not None or args.fixed_ev not in (None, 0):
            parser.error("--stage-a uses the noon-nohaze/noon pair at EV100 0. For one take use --fixed-ev and --neutral")
        args.fixed_ev, args.neutral = 0, True
    extra = []
    if args.fixed_ev is not None:
        if not -10 <= args.fixed_ev <= 20:
            parser.error("fixed EV100 must be between -10 and 20")
        extra.append(f"-MurimFixedEV={args.fixed_ev:.6f}")
    if args.neutral:
        extra.append("-MurimNeutral")
    if args.routes is None:
        args.routes = "axis,gate" if args.stage_a else "gate,axis,hall"
    defaults = {**ROUTES, **WATER}
    routes = list({"all": ROUTES, "water": WATER}.get(args.routes, args.routes.split(",")))
    if not set(routes) <= defaults.keys() or len(set(routes)) != len(routes):
        parser.error("unknown or repeated route")
    if args.condition is not None:
        base, sep, control = args.condition.partition("-")
        if base not in capture.CONDITIONS or (sep and not capture.CONTROLS.get(control)):
            parser.error("unknown condition or unsupported layer control")
    try:
        for preset in capture.PRESETS if args.preset == "both" else [args.preset]:
            for name in routes:
                conditions = ("noon-nohaze", "noon") if args.stage_a else (args.condition or defaults[name],)
                for condition in conditions:
                    take(name, preset, condition, args.dry_run, extra=extra, async_png=args.async_png)
    except (OSError, KeyError, TypeError, ValueError, OverflowError) as error:
        print(f"Motion capture blocked: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
