"""Continuous native-size inspection walks. These are offscreen diagnostics, never Stage C.

  python tools/shuangjin/engine/motion_pass.py --dry-run
  python tools/shuangjin/engine/motion_pass.py --preset low --routes gate,axis,hall
  python tools/shuangjin/engine/motion_pass.py --packaged --routes hall,axis --condition rain --async-png
  python tools/shuangjin/engine/motion_pass.py --stage-a --dry-run
  python tools/shuangjin/engine/motion_pass.py --stage-a --async-png
  python tools/shuangjin/engine/motion_pass.py --routes hall --condition noon-nohaze --fixed-ev 0 --neutral
  python tools/shuangjin/engine/motion_pass.py --routes hall-steps,hall-descent --condition noon --async-png
  python tools/shuangjin/engine/motion_pass.py --routes street --condition firstlight --async-png
  python tools/shuangjin/engine/motion_pass.py --routes axis --condition rainbefore --async-png
  python tools/shuangjin/engine/motion_pass.py --routes water --condition rain        port and Home Valley water

Each take gets a fresh process, a unique run ID and an evidence folder under
Saved/PlaytestCaptures/crossings/motion. Keep all PNGs, sidecars and UE traces.
The hook writes to Saved/PlaytestCaptures first. Interrupted takes stay there.
Walks keep time moving. Exposure adapts unless --fixed-ev is given.

--packaged runs the same inspection route in the verified Win64 build.
The package contains only the city. Home Valley needs an editor run.

--async-png compresses up to four frames on worker threads. The pictures use
the same encoder and level. The engine still writes each PNG before its sidecar
and in order, and a missing or failed frame fails the take without a clip.

Stage A repeats the SJ-03 lateral return and the short SJ-02 gate turn at
dry noon with haze off, then on. Both use the form stills' neutral override
and EV100 0. Override --routes to include the hall or full street. Fixed or
neutral walks go under motion/diagnostics. The manifest records the actual
view settings and measured EV100 on every frame. Review stills separately
for the scale figure and use capture.py for frozen lamp comparisons.

The optional hall-steps pass follows the six risers at the front of D4-02.
Keep hall for comparisons with earlier recordings. Its climb begins on the
veranda. Use hall-descent for a separate look down the stairs from inside
with fixed facing. Neither supplement runs by default or as part of all.
Use street with firstlight and dusk to follow the lamps through both transitions.
The standard dawn comparison still starts at 07:15.
Use axis with rainbefore to see the unlit signal in spring rain, then repeat at
the usual 18:30. The sun moves between these takes. Use frozen lamp controls
on stills to isolate a single contribution at one hour.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from pathlib import Path

from PIL import Image, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture  # noqa: E402
from tools.shuangjin.engine import audit_evidence as audit, package  # noqa: E402
from views import HALL_DOORS, WALK, pose  # noqa: E402

FPS = capture.CLIP_FPS
SEED = 20260101
WALK_SPEED = 160  # cm/s. UE clamps anything below 150.
REACH_CM = 45  # MurimPlaytestHookSubsystem::AdvanceContinuousRecordingAndRoute
ROUTES = {"gate": "noon", "axis": "rain", "hall": "rain", "street": "noon", "ridge": "rain"}

# arch/landmarks/hall.py puts six 15 cm risers at E302.0 through E304.0, spaced 40 cm apart.
# Extend the ramp 12.5 cm at each end for the easing in flight(). This keeps the eye near
# 1.6 m above the steps without a vertical jump at each nosing. Preserve the approach and turn.
HALL_RISERS = (capture.HALL[0], (301.875, 259, 10), (304.125, 259, 10.9))
HALL_APPROACHES = {
    "hall": capture.HALL[:-1],
    "hall-steps": HALL_RISERS,
    "hall-descent": HALL_RISERS,
}
# Keep "all" identical to the original five walks.
CITY_ROUTES = {**ROUTES, "hall-steps": "rain", "hall-descent": "rain"}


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


# The hook turns the camera to its next waypoint and holds that heading until it has come within 45 cm. A waypoint just
# beyond that distance therefore steers exactly one frame. A walk is planned as one direction for every frame, and
# waypoints() writes those directions down. The view then turns by the planned angle in each frame, without the beat
# between waypoint and frame spacing that read as stutter.
STRIDE = WALK_SPEED / FPS
CORNER_TURN, ROUND_TURN = 1.2, 2.45  # most degrees in one frame, at a street corner and in the 1.25 m turnaround
EASE = 12  # frames in which a corner starts to turn, and again stops


def waypoints(start, directions):
    """The waypoints that make the hook walk one stride along every unit vector. Returns them and the end position."""
    here, out, index = tuple(start), [], 0
    while index < len(directions):
        way, count = directions[index], 1
        while index + count < len(directions) and directions[index + count] == way:
            count += 1
        reach = REACH_CM + STRIDE / 2 + (count - 1) * STRIDE
        out.append(tuple(p + d * reach for p, d in zip(here, way)))
        here = tuple(p + d * STRIDE * count for p, d in zip(here, way))
        index += count
    return out, here


def corner(before, after):
    """Unit vectors for each frame of an eased turn, and how far before the corner point it has to begin."""
    angle = math.acos(max(-1., min(1., math.sumprod(before, after))))
    if angle < 1e-4:
        return [], 0.
    frames = math.ceil(math.degrees(angle) / CORNER_TURN) + EASE
    rates = [min(1., (i + .5) / EASE, (frames - i - .5) / EASE) for i in range(frames)]
    out, turned = [], 0.
    for rate in rates:
        turned += rate / sum(rates)
        a = math.sin((1 - turned) * angle) / math.sin(angle)
        b = math.sin(turned * angle) / math.sin(angle)
        out.append(tuple(a * u + b * v for u, v in zip(before, after)))
    # The turn is symmetric apart from its last frame, so it leaves the first line as far from the corner as it joins
    # the second. Solve start + travel = corner + s * after for the distance along the first line.
    travel = [STRIDE * sum(axis) for axis in zip(*out)]
    c = math.cos(angle)
    first, second = math.sumprod(travel, before), math.sumprod(travel, after)
    return out, (first - c * second) / (1 - c * c)


def flight(start, points, heading=None):
    """One direction per frame from start through every corner to the last point."""
    chain = [tuple(start), *points]
    points = [b for a, b, c in zip(chain, chain[1:], [*chain[2:], None])  # a mark on a straight line is no corner
              if c is None or math.sumprod(unit(a, b), unit(b, c)) < 1 - 1e-9]
    here, frames, way = tuple(start), [], heading
    for index, point in enumerate(points):
        ahead = unit(here, point)
        if way is not None and math.sumprod(way, ahead) < 1 - 1e-9 and not frames:
            frames, _ = corner(way, ahead)  # leave a standstill with the same ease
            here = tuple(p + STRIDE * sum(d[k] for d in frames) for k, p in enumerate(here))
            ahead = unit(here, point)
        turn, setback = corner(ahead, unit(point, points[index + 1])) if index + 1 < len(points) else ([], 0.)
        straight = max(0, round((math.dist(here, point) - setback) / STRIDE))
        frames += [ahead] * straight
        here = tuple(p + d * STRIDE * straight for p, d in zip(here, ahead))
        if turn:
            # The straight ends on a whole frame, up to half a stride off. Turn to the next point from where that puts us.
            bend = tuple(p + d * setback for p, d in zip(here, ahead))
            turn, _ = corner(ahead, unit(bend, points[index + 1]))
            frames += turn
            here = tuple(p + STRIDE * sum(d[k] for d in turn) for k, p in enumerate(here))
        way = frames[-1]
    return frames


def unit(a, b):
    length = math.dist(a, b)
    if not length:
        raise ValueError(f"no distance to walk at {a}")
    return tuple((v - u) / length for u, v in zip(a, b))


def turnaround():
    """Directions for a loop on flat floor from facing east to facing west, back on the line it left.

    In the hall the reserved training space runs to E316. From E311 this
    1.25 m radius turn reaches E314.7. At the gate it stays east of E282.
    set_camera_pose would mark a camera cut and discard temporal history.
    """
    def loop(outward):
        inward = (180 + 2 * outward) / ROUND_TURN
        outward /= ROUND_TURN
        steps = [-1. if i < outward or outward + inward <= i < 2 * outward + inward else 1. if i < outward + inward else 0.
                 for i in (k + .5 for k in range(math.ceil(2 * outward + inward)))]
        half = EASE // 2
        steps = [0.] * half + steps + [0.] * half  # ease every change of direction
        rates = [sum(steps[max(0, i - half):i + half + 1]) / (2 * half + 1) for i in range(len(steps))]
        scale, heading, out = math.pi / sum(rates), 0., []
        for rate in rates:
            heading += rate * scale
            out.append((math.cos(heading), math.sin(heading), 0.))
        return out

    # Bisect the outward sweep, so that the loop closes on its own line.
    low, high = 40., 80.
    for _ in range(50):
        middle = (low + high) / 2
        low, high = (middle, high) if sum(d[1] for d in loop(middle)) > 0 else (low, middle)
    return loop(low) + [(-1., 0., 0.)] * EASE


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
    if name in HALL_APPROACHES:
        points = (*HALL_APPROACHES[name], (311, 259, 10.9))
    else:
        points = (*(WALK if name == "street" else WALK[2:]), (282, 259, 10))
    marks = [capture.plan_to_ue(e, s, h + capture.EYE) for e, s, h in points]
    if name == "hall-descent":
        # Following the grade tilts too late to see the first nosing. Keep the
        # same climb in reverse and look ahead at the next few treads.
        back, _ = waypoints(marks[-1], flight(marks[-1], marks[-2::-1]))
        back[-1] = marks[0]  # script() adds the final reach allowance for a held bearing
        return (*marks[-1], 180., -43.5), True, [back]
    out = flight(marks[0], marks[1:])
    there, here = waypoints(marks[0], out)
    around, here = waypoints(here, turnaround())
    home = marks[-2::-1]
    while len(home) > 1 and home[0][1:] == home[1][1:]:  # head for the far end of the straight that the loop ends on
        home.pop(0)
    back, _ = waypoints(here, flight(here, home, (-1., 0., 0.)))
    x, y, z = marks[0]
    dx, dy, dz = out[0]
    pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    return (x, y, z, math.degrees(math.atan2(dy, dx)), pitch), False, [there, around, back]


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
    if name in HALL_APPROACHES:
        steps += capture.use_doors(HALL_DOORS)
        steps += [{"op": "assert_state", "target": "door_fully_open", "output": leaf, "flag": True}
                  for leaf in ("D4-02_Door_01", "D4-02_Door_02")]
    x, y, z, yaw, pitch = first
    steps += [clock, weather, *layers[:1],
              {"op": "set_camera_pose", "x": x, "y": y, "z": z, "yaw": yaw, "pitch": pitch},
              *capture.settle_light(clock, capture.FIRST_SETTLE_FRAMES)]
    opening = FPS if legs else STILL_FRAMES
    record = {"op": "record_begin", "clipStem": stem, "fps": FPS, "maxFrames": opening}
    steps += [record, {"op": "wait_frames", "frames": opening}]
    result["evidence"] = [f"{stem}.clip.json"]
    start = first[:3]
    for index, leg in enumerate(legs):
        if hold_facing:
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


def check_frame(folder, stem, preset, condition, expected, frame, *, extra=(), valley=False, packaged=False, hall=False):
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
          and meta["packaged"] is packaged and meta["captureMethod"] == "offscreenViewport",
          f"wrong render settings at {index}")
    check_camera(meta, expected, index)
    check(meta["lensBlocked"] is False, f"blocked lens at {index}")
    if hall:
        capture.check_doors(meta, "SJ-04-open-court", required=True)
    family = check_environment(meta, condition, frame, extra=extra, valley=valley)
    with Image.open(png) as image:
        check(image.format == "PNG" and image.size == (width, height), f"invalid native image {index}")
        luma = image.convert("L")
        check(ImageStat.Stat(luma).mean[0] >= 2.0, f"black motion frame {index}")
        lo, hi = luma.getextrema()
        check(lo != hi, f"uniform motion frame {index}")
    return {"frameId": meta["frameId"], "file": png.name, "sha256": capture.digest(png),
            "metadataSha256": capture.digest(sidecar), "ev100": meta["ev100"], "diagnostics": family}


def verify(folder, plan, preset, *, packaged=False, hall=False):
    samples = timeline(folder, plan, preset)
    stem = plan["id"]
    frames = folder / f"{stem}_frames"
    check(len(list(frames.glob("*.png"))) == len(list(frames.glob("*.meta.json"))) == len(samples),
          "missing or extra frames or sidecars")

    def inspect(sample):
        return check_frame(frames, stem, preset, plan["condition"], *sample, extra=plan.get("viewFlags", ()),
                           valley=plan.get("map") == VALLEY_MAP, packaged=packaged, hall=hall)

    with ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(inspect, samples))
    check(all(a["frameId"] < b["frameId"] for a, b in zip(records, records[1:])), "nonmonotonic game frames")
    return records


def take(name, preset, condition, dry_run, *, extra=(), async_png=False, diagnostic=False, packaged=False):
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
    check(shutil.disk_usage(capture.ROOT).free > estimate, "insufficient space for native frames")
    folder = capture.SHOTS / "motion"
    if packaged:
        folder /= "packaged"
    if extra:
        folder /= "diagnostics"
    folder /= stem
    evidence = record(folder, name, plan, preset, encoding, estimate, diagnostic=diagnostic, packaged=packaged)
    frames = verify(folder, plan, preset, packaged=packaged, hall=name in HALL_APPROACHES)
    hashes = {f: capture.digest(folder / f) for f in ["session.json", *plan["evidence"]]}
    with (folder / "manifest.json").open("x", encoding="utf-8") as out:
        json.dump({"schemaVersion": 1, "runId": stem, "route": name, "preset": preset, "condition": condition,
                   "evidence": evidence, "viewFlags": list(extra), "sha256": hashes, "frames": frames}, out, indent=1, allow_nan=False)
    print(f"Verified {len(frames)} native frames and sidecars for {stem}, {evidence}. Visual review pending.", flush=True)


def record(folder, name, plan, preset, encoding, estimate, *, diagnostic, packaged):
    stem, condition = plan["id"], plan["condition"]
    width, height = plan["resolution"]
    world = world_of(name)
    if packaged:
        check(world == capture.MAP, "the package contains only Shuangjin")
        build = package.verify()
        archive = package.archive()
        game = archive / package.GAME
        check(shutil.disk_usage(game).free > estimate, "insufficient space in the packaged game for native frames")
    else:
        check(capture.map_is_inspected(), "map inspection missing or stale")
        build = capture.build_facts()
        game = capture.ROOT
    check(all(build.get(k) for k in audit.BUILD_KEYS), "missing build provenance")
    evidence = capture.evidence(build, diagnostic)
    folder.mkdir(parents=True)
    path = game / f"Saved/Crossings/{stem}.json" if packaged else folder / "script.json"
    capture.write(path, plan)
    if packaged:
        shutil.copyfile(path, folder / "script.json")
    args = [f"-PlaytestScript={path.relative_to(game).as_posix()}",
            f"-PlaytestRunId={stem}", "-PlaytestFrameMetadata", f"-ForceSeed={SEED}",
            f"-MurimPlaytestIni=Saved/Playtest/{stem}.ini", "-RenderOffscreen", "-MurimNoCursorWarp", "-Windowed",
            f"-ResX={width}", f"-ResY={height}", "-ForceRes", "-nosound", "-nosplash", "-unattended",
            "-usefixedtimestep", f"-fps={FPS}", "-Deterministic", "-devlog", "-stdout", "-FullStdOutLogOutput",
            *encoding, *plan.get("viewFlags", ())]
    if not packaged:
        args[:0] = [world, "-game"]
    valley = {"valleySha256": valley_digest()} if world == VALLEY_MAP else {}
    capture.write(folder / "session.json", {"schemaVersion": 1, "runId": stem, "route": name, "preset": preset, **valley,
                  "condition": condition, "diagnostic": True, "evidence": evidence, "build": build, "arguments": args,
                  "scriptSha256": capture.digest(path)})
    print(folder.relative_to(capture.ROOT), flush=True)
    if packaged:
        command = [str(archive / package.EXE), *args]
        code = package.run_playtest(command, package.LOGS / f"{stem}.log", game)
    else:
        code = capture.launch(args, stem + ".log", {}, success="Playtest script finished: PASS")
    check(code == 0, f"UE failed for {stem}")
    if name in WATER and not packaged:
        log = (capture.ROOT / f"Saved/Crossings/logs/{stem}.log").read_text(encoding="utf-8", errors="replace")
        check(f"Load map complete {world}" in log, f"wrong map for {stem}")
        check(not valley or valley["valleySha256"] == valley_digest(), "Home Valley changed during capture")
    if packaged:
        check(capture.digest(path) == capture.digest(folder / "script.json"), "packaged script changed during capture")
        check(build == package.verify(), "package changed during capture")
    else:
        latest = capture.build_facts()
        check(all(build[k] == latest[k] for k in build if k != "dirty"), "build changed during capture")
    for item in [*plan["evidence"], f"{stem}_frames"]:
        # A package archive and the checkout can live on different drives.
        shutil.move(game / "Saved/PlaytestCaptures" / item, folder / item)
    return evidence


def options(argv, defaults):
    """Read and check the command line: (args, routes, extra engine arguments). defaults: {route: its condition}."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--preset", choices=[*capture.PRESETS, "both"], default="both")
    parser.add_argument("--routes", help="all, water or comma-separated " + ", ".join(defaults))
    parser.add_argument("--condition", help="override route defaults, e.g. dawn, rain, noon-nohaze or rain-nolamps")
    parser.add_argument("--fixed-ev", type=float, help="hold EV100 between -10 and 20 and disable local exposure")
    parser.add_argument("--neutral", action="store_true", help="apply the neutral lighting-only viewport override")
    parser.add_argument("--stage-a", action="store_true", help="pair neutral noon-nohaze and noon at EV100 0 on axis,gate")
    parser.add_argument("--packaged", action="store_true", help="use the verified Win64 city package offscreen")
    parser.add_argument("--async-png", action="store_true", help="encode up to four native PNG frames concurrently")
    parser.add_argument("--diagnostic", action="store_true",
                        help="allow an uncommitted build, for trials. The report says that it is no release evidence")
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
    routes = list({"all": ROUTES, "water": WATER}.get(args.routes, args.routes.split(",")))
    if not set(routes) <= defaults.keys() or len(set(routes)) != len(routes):
        parser.error("unknown or repeated route")
    if args.packaged and any(world_of(name) != capture.MAP for name in routes):
        parser.error("the package contains only Shuangjin. Use port-still,port-moving for its water routes")
    if args.condition is not None:
        base, sep, control = args.condition.partition("-")
        if base not in capture.CONDITIONS or (sep and not capture.CONTROLS.get(control)):
            parser.error("unknown condition or unsupported layer control")
    return args, routes, extra


def main(argv=None):
    defaults = {**CITY_ROUTES, **WATER}
    args, routes, extra = options(argv, defaults)
    try:
        # A cook can replace the game and its Saved directory between presets.
        # Protect the entire comparison. The editor launcher takes its own lock.
        with package.Lock() if args.packaged and not args.dry_run else nullcontext():
            for preset in capture.PRESETS if args.preset == "both" else [args.preset]:
                for name in routes:
                    conditions = ("noon-nohaze", "noon") if args.stage_a else (args.condition or defaults[name],)
                    for condition in conditions:
                        take(name, preset, condition, args.dry_run, extra=extra, async_png=args.async_png,
                             diagnostic=args.diagnostic, packaged=args.packaged)
    except (OSError, KeyError, TypeError, ValueError, OverflowError) as error:
        print(f"Motion capture blocked: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
