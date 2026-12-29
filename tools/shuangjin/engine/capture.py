"""HUD-free captures from the real game loop (-game with the playtest hook, offscreen).

  python tools/shuangjin/engine/capture.py --views SJ-01,SJ-03 --conditions rain,noon
  python tools/shuangjin/engine/capture.py --views all --conditions dawn,noon,rain,night
  python tools/shuangjin/engine/capture.py --preset low --views SJ-01,SJ-03
  python tools/shuangjin/engine/capture.py --views returns,shops-D2 --conditions noon      study sets from views.py
  python tools/shuangjin/engine/capture.py --views SJ-04-south,SJ-04-away --conditions noon,noon-lampson,noon-nolamps --fixed-ev 0
  python tools/shuangjin/engine/capture.py --resume --preset both --views all --conditions dawn,noon,rain,night
                                                                     only what this build still lacks, 45 views a launch
  python tools/shuangjin/engine/capture.py --port-sheet              v0.2.0 baselines beside their new views
  python tools/shuangjin/engine/capture.py --sheet                  contact sheet of the latest captures
  python tools/shuangjin/engine/capture.py --motion all             frame sequences in crossings/motion
  python tools/shuangjin/engine/capture.py --boards round1          one sheet per condition in Saved/Previews/engine
  python tools/shuangjin/engine/capture.py --write-scripts          refresh tests/playtest/crossings/*.json

PNGs land in Saved/PlaytestCaptures/crossings/<preset>/<view>__<condition>.png, each with a .json record beside it.
Epic is 2560x1440, Low 1920x1080. A condition can carry one control, for example `noon-nohaze` or `rain-nostreaks`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import uuid
from collections.abc import Sequence
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
import compiled  # noqa: E402
from run import ROOT, cached_file_sha256, clean_engine_config, launch, map_is_inspected, strip_editor_litter  # noqa: E402
from tools.shuangjin.common.frame import ue as plan_to_ue  # noqa: E402
from views import (  # noqa: E402
    CONTROL_ONLY, DOOR_IDS, EYE, HALL_DOOR_IDS, HALL_DOORS, OPEN_DOORS, PORT_PAIRS, STUDIES, VIEWS, WALK, pose, select,
)

MAP = "/Game/Maps/L_ShuangjinCrossings"
HOOK_OUT = ROOT / "Saved/PlaytestCaptures"  # the playtest hook writes flat names here
SHOTS = HOOK_OUT / "crossings"
SCRIPTS = ROOT / "tests/playtest/crossings"
TICKS_PER_HOUR = 1800
CLEAR, MIST, RAIN, SNOW = range(4)
SPRING, SUMMER, AUTUMN, WINTER = range(4)
CONDITIONS = {  # hour of day, season, day of season, weather
    "dawn": (7.25, SPRING, 3, CLEAR),
    "firstlight": (5.2, SPRING, 3, CLEAR),  # Start at 05:12 to see the whole lamp fade on the street walk.
    "noon": (12.0, SPRING, 3, CLEAR),
    "rain": (18.5, SPRING, 3, RAIN),
    "rainbefore": (17.8, SPRING, 3, RAIN),  # 17:48 leaves time for the whole axis walk before the lamps rise.
    "rainnoon": (12.0, SPRING, 3, RAIN),
    "mist": (9.0, AUTUMN, 3, MIST),
    "night": (22.5, SPRING, 3, CLEAR),
    "dusk": (18.0, AUTUMN, 3, CLEAR),
    "snow": (12.0, WINTER, 3, SNOW),
    # Complete the four weather states at each profile phase. Keep the original
    # 09:00 mist and 18:00 autumn walk independent of these same-hour comparisons.
    "mistdawn": (7.25, AUTUMN, 3, MIST),
    "raindawn": (7.25, SPRING, 3, RAIN),
    "snowdawn": (7.25, WINTER, 3, SNOW),
    "mistnoon": (12.0, AUTUMN, 3, MIST),
    "evening": (18.5, SPRING, 3, CLEAR),
    "mistevening": (18.5, AUTUMN, 3, MIST),
    "snowevening": (18.5, WINTER, 3, SNOW),
    "mistnight": (22.5, AUTUMN, 3, MIST),
    "rainnight": (22.5, SPRING, 3, RAIN),
    "snownight": (22.5, WINTER, 3, SNOW),
}
STAFF_LIFTS = {"staff0": 0, "staff10": 10, "staff100": 100}
LAMP_CONTROLS = {"noemission": "lamp_emission", "nolamps": "lamp_spill", "nobloom": "bloom",
                 "lampson": "force_lamps"}
CONTROLS = {  # remove one layer or place a diagnostic subject
    "nohaze": "fog", "nostreaks": "weather_sprites", "nosun": "sun_and_moon", **LAMP_CONTROLS,
    "figure": None,  # a dark 1.75 m stand-in, placed per view
    **dict.fromkeys(STAFF_LIFTS),
}
FIGURE_AHEAD_CM, FIGURE_ASIDE_CM = 480.0, 90.0
CHECKS = {"PT-31": "dawn", "PT-32": "noon", "PT-33": "rain", "PT-34": "night"}
PRESETS = {"epic": ("Epic", 2560, 1440), "low": ("Low", 1920, 1080)}
SETTLE_FRAMES = 75       # Lumen, TSR and exposure settle after each camera cut
FIRST_SETTLE_FRAMES = 180
CLOCK_TOLERANCE_TICKS = 12  # 24 game seconds. The clock runs for the last 12 frames, two ticks in three frames.
MAX_VIEWS_PER_SCRIPT = 60
# Forcing the weather sets its state but not how long it holds. The hold starts at 7200 ticks with the session, one
# tick a frame at most, and then the season decides. Frames per view: 184, 49 more while rain or snow settles, 41 for
# each door press and 105 for the first settle. A new session renews the hold before SESSION_TICKS are planned. The
# other 3200 ticks are for shaders that still compile on a cold or slow machine.
SESSION_TICKS, VIEW_TICKS, WET_TICKS, DOOR_TICKS, FIRST_TICKS = 4000, 184, 49, 41, 105
MAX_SCRIPT_BYTES = 65000  # the loader caps a script at 64 KiB
RUN_ID_RE = re.compile(r"[0-9a-f]{32}")


def shot_name(view, condition, preset):
    return f"XC-{preset}-{view}__{condition}.png"


def use_doors(poses):
    """The player's own action. It proves nothing alone, so follow it with doors_are."""
    steps = []
    for x, y, z, yaw, pitch in poses:
        steps += [{"op": "set_camera_pose", "x": x, "y": y, "z": z, "yaw": yaw, "pitch": pitch},
                  {"op": "interact_door"}, {"op": "wait_seconds", "durationSec": 0.9}]
    return steps


def doors_are(ids, opened):
    return [{"op": "assert_state", "target": "door_fully_open", "output": door, "flag": opened} for door in ids]


def toggle_for_view(name, opened):
    return use_doors(OPEN_DOORS.get(name, ())) + doors_are(DOOR_IDS.get(name, ()), opened)


def layer_step(layer, shown):
    return {"op": "show_layer", "target": layer, "flag": shown}


def figure_step(place):
    x, y, z, yaw, _ = place
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return {"op": "scale_figure", "flag": True, "x": round(x + c * FIGURE_AHEAD_CM - s * FIGURE_ASIDE_CM, 1),
            "y": round(y + s * FIGURE_AHEAD_CM + c * FIGURE_ASIDE_CM, 1), "z": z - EYE * 100, "yaw": yaw + 160}


def open_session():
    return [{"op": "start_session"}, {"op": "toggle_hud"}, layer_step("engine_messages", False),
            {"op": "wait_frames", "frames": 60}]


def renew_session():
    """Back to the title and in again, as between two scripts of a batch. The graphics settings are not touched."""
    return [{"op": "return_to_title"}, *open_session()]


def settle_light(clock, frames, *, freeze=False):
    """Load behind the first wait, then let light and exposure settle again at the hour that was asked for.

    The clock runs while shaders compile, up to 2.4 game hours, so what the eye adapted to until then may be a later
    hour. `freeze` holds the same tick on both sides of a lamp comparison.
    """
    return [{"op": "wait_frames", "frames": frames}, {"op": "wait_ready"},
            clock, {"op": "wait_frames", "frames": SETTLE_FRAMES},
            dict(clock, flag=freeze), {"op": "wait_frames", "frames": 12}]


def view_ticks(name, condition):
    wet = CONDITIONS[condition.partition("-")[0]][3] in (RAIN, SNOW)
    return VIEW_TICKS + wet * WET_TICKS + 2 * DOOR_TICKS * len(OPEN_DOORS.get(name, ()))


def steps_for(views, condition, preset, *, freeze=False, spent=None):
    """`spent` holds the ticks already used in this session. The caller passes it on from one condition to the next."""
    base, _, control = condition.partition("-")
    hour, season, day, weather = CONDITIONS[base]
    clock = {"op": "force_clock", "year": 1, "season": season, "day": day, "tickInDay": round(hour * TICKS_PER_HOUR),
             "speed": 1, "flag": False}
    steps = [clock, {"op": "force_weather", "speed": weather, "flag": True}]
    if control in STAFF_LIFTS:
        if views != ["SJ-04-shadow"]:
            raise ValueError("The lift trial requires the single SJ-04-shadow view")
        x, y, z = plan_to_ue(296.5, 259, 10.0)
        steps.append({"op": "shadow_staff", "flag": True, "x": x, "y": y, "z": z, "yaw": 75,
                      "speed": STAFF_LIFTS[control]})
    if CONTROLS.get(control):
        steps.append(layer_step(CONTROLS[control], control == "lampson"))
    setup, settle = list(steps), True
    for name in views:
        x, y, z, yaw, pitch = pose(name)
        if spent is not None:
            if spent[0] and spent[0] + FIRST_TICKS + view_ticks(name, condition) > SESSION_TICKS:
                steps += [*renew_session(), *setup]
                spent[0], settle = 0, True
            spent[0] += view_ticks(name, condition) + settle * FIRST_TICKS
        steps += toggle_for_view(name, True)
        frames = FIRST_SETTLE_FRAMES if settle else SETTLE_FRAMES
        settle = False
        if control == "figure":
            steps.append(figure_step(pose(name)))
        steps += [{"op": "set_camera_pose", "x": x, "y": y, "z": z, "yaw": yaw, "pitch": pitch},
                  *settle_light(clock, frames, freeze=freeze),
                  {"op": "capture_screenshot", "output": shot_name(name, condition, preset)}]
        if freeze:
            steps.append(clock)  # Let the next camera, door and weather simulation settle normally.
        steps += toggle_for_view(name, False)
    if control in STAFF_LIFTS:
        steps.append({"op": "shadow_staff", "flag": False})
    elif control:
        steps.append(layer_step(CONTROLS[control], control != "lampson") if CONTROLS[control]
                     else {"op": "scale_figure", "flag": False})
    return steps


def lamp_trials(conditions):
    """The unmodified anchor needs the same clock hold, including when split across batches."""
    parts = (condition.partition("-") for condition in conditions)
    return {base for base, _, control in parts if control in LAMP_CONTROLS}


def script(name, views, conditions, preset, *, frozen=None):
    label, width, height = PRESETS[preset]
    if frozen is None:
        frozen = lamp_trials(conditions)
    begin, *rest = open_session()
    steps = [begin, {"op": "ui_set_graphics_preset", "target": label, "upscaler": "TSR", "renderScale": 100.0,
                     "sharpness": 0.35}, *rest]
    spent = [0]
    for condition in conditions:
        steps += steps_for(views, condition, preset, freeze=condition.partition("-")[0] in frozen, spent=spent)
    steps.append({"op": "quit_app"})
    # Kind "Capture" forces the Epic preset, so Low runs use "Measure".
    return {"schemaVersion": 1, "id": name, "kind": "Capture" if preset == "epic" else "Measure",
            "resolution": [width, height],
            "evidence": [shot_name(v, c, preset) for c in conditions for v in views], "steps": steps}


def script_text(data):
    return json.dumps(data, separators=(",", ":"))


def split_batches(views, conditions, preset, frozen):
    """Several conditions share a script while they fit. A set with many doors also splits by view."""
    per_script = max(1, MAX_VIEWS_PER_SCRIPT // len(views)) if len(views) < MAX_VIEWS_PER_SCRIPT else 1
    pending = [(views, conditions[i:i + per_script]) for i in range(0, len(conditions), per_script)]
    done = []
    while pending:
        some, batch = pending.pop(0)
        if len(some) > 1 and len(script_text(script("XC-run-000", some, batch, preset, frozen=frozen))) > MAX_SCRIPT_BYTES:
            middle = (len(some) + 1) // 2
            pending[:0] = [(some[:middle], batch), (some[middle:], batch)]
        else:
            done.append((some, batch))
    return done


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = script_text(data)
    if len(text) > MAX_SCRIPT_BYTES:
        raise SystemExit(f"{path.name} is {len(text)} bytes, over the loader's 64 KiB limit. Use fewer views.")
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


def start_on_the_right(settings):
    """The game saves the shoulder she was last seen over. Without this, a run that stopped after a swap turns the next.

    Leaving the line out is not enough: the game would then take the side from the player's own settings.
    """
    section, key = "[/Script/MurimGame.MurimUserSettings]", "bHeroLeftShoulder"
    lines = settings.read_text(encoding="utf-8-sig").splitlines() if settings.is_file() else []
    lines = [line for line in lines if line.partition("=")[0].strip() != key]
    if section not in lines:
        lines.append(section)
    lines.insert(lines.index(section) + 1, f"{key}=False")
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def write_scripts():
    """The committed review scripts, one per hour or weather and preset."""
    stops = [v for v in VIEWS if v not in CONTROL_ONLY]
    for check, condition in CHECKS.items():
        for preset in PRESETS:
            name = f"{check}-{condition}-{preset}"
            write(SCRIPTS / f"{name}.json", script(name, stops, [condition], preset))
    import presets  # It borrows this module, so it is imported late.
    write(SCRIPTS / f"{presets.CHECK}-presets.json", presets.script())
    print(f"wrote {len(CHECKS) * len(PRESETS) + 1} scripts to {SCRIPTS.relative_to(ROOT)}")


def sheet(files, target, columns=3, width=640):
    from PIL import Image, ImageDraw
    tiles = []
    for path in files:
        image = Image.open(path).convert("RGB")
        image = image.resize((width, round(width * image.height / image.width)), Image.LANCZOS)
        ImageDraw.Draw(image).text((8, 6), path.stem, fill=(255, 240, 120))
        tiles.append(image)
    height = max(t.height for t in tiles)
    rows = -(-len(tiles) // columns)
    board = Image.new("RGB", (columns * width, rows * height))
    for index, tile in enumerate(tiles):
        board.paste(tile, (index % columns * width, index // columns * height))
    target.parent.mkdir(parents=True, exist_ok=True)
    board.save(target, quality=90)
    print(f"sheet {target.relative_to(ROOT)}")


def condition_sheets(label, preset):
    """One board per condition from the newest captures: Saved/Previews/engine/<label>_<condition>.jpg."""
    for condition in [*CONDITIONS, *(f"{c}-{x}" for c in CONDITIONS for x in CONTROLS)]:
        files = [SHOTS / preset / f"{view}__{condition}.png" for view in (*VIEWS, *STUDIES)]
        files = [f for f in files if f.is_file()]
        if files:
            tag = "" if preset == "epic" else f"_{preset}"
            sheet(files, ROOT / f"Saved/Previews/engine/{label}{tag}_{condition}.jpg", columns=min(4, len(files)), width=800)


def port_sheet(preset):
    """v0.2.0 baseline on the left, the view that answers it on the right. Missing captures are named, not skipped."""
    files, missing = [], []
    for baseline, (view, condition) in PORT_PAIRS.items():
        old = ROOT / f"tests/playtest/baselines/v0.2.0/{baseline}.png"
        new = SHOTS / preset / f"{view}__{condition}.png"
        if new.is_file():
            files += [old, new]
        else:
            missing.append(new.stem)
    if files:
        tag = "" if preset == "epic" else f"_{preset}"
        sheet(files, ROOT / f"Saved/Previews/engine/port_v020{tag}.jpg", columns=2, width=800)
    if missing:
        print(f"{len(missing)} of {len(PORT_PAIRS)} port views not captured: {', '.join(missing)}")
    return int(bool(missing))


# Clips for judging shimmer, ghosting, haze jumps, ripples and wind. One picture per game step at 30 steps a second.
# A clip is a condition and either a standing view, plan points to walk, or a sideways move of a view in centimetres.
STREET = ((183, 388, 5.6), *WALK)
AXIS = ((291, 259, 10.0), (281.5, 259, 10.0))
HALL = ((297.5, 259, 10.0), (304.5, 259, 10.0), (307.5, 259, 10.9), (314, 259, 10.9))
CLIPS = {"walk-out": ("noon", STREET), "walk-back": ("noon", STREET[::-1]), "axis-tower": ("rain", AXIS),
         "hall-in": ("rain", HALL), "hall-out": ("rain", HALL[::-1]), "pan-noon": ("noon", ("SJ-05-ridge", 400)),
         "pan-mist": ("dawn", ("SJ-02-4-back", 300)), "rain-street": ("rain", "SJ-05-street"),
         "water-gap": ("noon", "arrival-gap"), "dawn-arch": ("dawn", "SJ-01-arch")}
CLIP_FRAMES, CLIP_FPS, WALK_CM_PER_SEC, PAN_CM_PER_SEC, MAX_CLIP_FRAMES = 120, 30, 800.0, 150.0, 700
KEPT_EVERY = 5  # every fifth picture stays on disk, the film holds them all
CORNER_CM = 350.0


def smooth_walk(points):
    """Round the corners into short chords, so the view turns like a head and not like a hinge."""
    raw = [plan_to_ue(e, s, h + EYE) for e, s, h in points]
    out = [raw[0]]
    for a, b, c in zip(raw, raw[1:], raw[2:]):
        reach_in, reach_out = min(CORNER_CM, math.dist(a, b) * .45), min(CORNER_CM, math.dist(b, c) * .45)
        p = [b[i] + (a[i] - b[i]) * reach_in / math.dist(a, b) for i in range(3)]
        q = [b[i] + (c[i] - b[i]) * reach_out / math.dist(b, c) for i in range(3)]
        for step in range(9):
            t = step / 8
            out.append(tuple((1 - t) ** 2 * p[i] + 2 * t * (1 - t) * b[i] + t * t * q[i] for i in range(3)))
    return [*out, raw[-1]]


def motion_steps(name):
    condition, path = CLIPS[name]
    hour, season, day, weather = CONDITIONS[condition]
    clock = {"op": "force_clock", "year": 1, "season": season, "day": day, "tickInDay": round(hour * TICKS_PER_HOUR),
             "speed": 1, "flag": False}
    steps = [clock, {"op": "force_weather", "speed": weather, "flag": True}]
    route, sideways, doors = [], isinstance(path[1], int), HALL_DOORS if name.startswith("hall") else ()
    leaves = HALL_DOOR_IDS if doors else ()
    if isinstance(path, str):
        start = pose(path)
    elif sideways:
        x, y, z, yaw, pitch = pose(path[0])
        right = (-math.sin(math.radians(yaw)) * path[1] / 2, math.cos(math.radians(yaw)) * path[1] / 2)
        start, route = (x - right[0], y - right[1], z, yaw, pitch), [(x + right[0], y + right[1], z)]
    else:
        first, *route = smooth_walk(path)
        start = (*first, math.degrees(math.atan2(route[0][1] - first[1], route[0][0] - first[0])), 0.0)
    x, y, z, yaw, pitch = (round(v, 2) for v in start)
    steps += use_doors(doors) + doors_are(leaves, True)
    steps += [{"op": "set_camera_pose", "x": x, "y": y, "z": z, "yaw": yaw, "pitch": pitch},
              *settle_light(clock, FIRST_SETTLE_FRAMES),
              {"op": "record_begin", "clipStem": f"XC-{name}", "fps": CLIP_FPS, "maxFrames": MAX_CLIP_FRAMES}]
    if route:
        steps.append({"op": "follow_route", "routeId": name, "output": f"XC-{name}.route.json", "flag": sideways,
                      "maxFrames": MAX_CLIP_FRAMES,
                      "stepSpeedCmPerSec": PAN_CM_PER_SEC if sideways else WALK_CM_PER_SEC,
                      "waypointsCm": [[round(v, 1) for v in p] for p in route]})
    else:
        steps.append({"op": "wait_frames", "frames": CLIP_FRAMES})
    return [*steps, {"op": "record_end", "clipStem": f"XC-{name}"}, *use_doors(doors), *doors_are(leaves, False)]


def check_clip(name, frames):
    """The recorder's own receipt must list exactly the pictures on disk, and a walk must reach its end."""
    clip = json.loads((HOOK_OUT / f"XC-{name}.clip.json").read_text(encoding="utf-8-sig"))
    count = len(frames)
    listed = clip["clipStem"] == f"XC-{name}" and clip["fps"] == CLIP_FPS and clip["frameCount"] == len(clip["frames"])
    if not listed or clip["frameCount"] != count or any(f.name != f"frame_{i:06d}.png" for i, f in enumerate(frames)):
        raise ValueError(f"receipt lists {clip['frameCount']} frames, {count} on disk")
    if isinstance(CLIPS[name][1], str):
        planned = CLIP_FRAMES
    else:
        trace = json.loads((HOOK_OUT / f"XC-{name}.route.json").read_text(encoding="utf-8-sig"))
        if trace["completed"] is not True:
            raise ValueError("the walk stopped before its end")
        planned = trace["sampleCount"]
    if not planned <= count < MAX_CLIP_FRAMES:
        raise ValueError(f"{count} frames for {planned} planned")


def is_black(path):
    from PIL import Image, ImageStat
    return ImageStat.Stat(Image.open(path).convert("L")).mean[0] < 2.0


def motion(names):
    steps = [{"op": "start_session"},
             {"op": "ui_set_graphics_preset", "target": "Epic", "upscaler": "TSR", "renderScale": 100.0, "sharpness": 0.35},
             {"op": "toggle_hud"}, layer_step("engine_messages", False),
             {"op": "wait_frames", "frames": 60}]
    for name in names:
        steps += motion_steps(name)
    path = ROOT / "Saved/Crossings/scripts/motion.json"
    write(path, {"schemaVersion": 1, "id": "XC-motion", "kind": "Measure", "resolution": [1280, 720],
                 "evidence": [f"XC-{n}" for n in names], "steps": [*steps, {"op": "quit_app"}]})
    for name in names:
        shutil.rmtree(HOOK_OUT / f"XC-{name}_frames", ignore_errors=True)
        for suffix in ("clip.json", "route.json"):
            (HOOK_OUT / f"XC-{name}.{suffix}").unlink(missing_ok=True)
    code = launch([MAP, "-game", f"-PlaytestScript={path.relative_to(ROOT).as_posix()}", "-ForceSeed=20260101",
                   "-MurimPlaytestIni=Saved/Playtest/crossings_motion.ini", "-RenderOffscreen", "-MurimNoCursorWarp",
                   "-Windowed", "-ResX=1280", "-ResY=720", "-ForceRes", "-nosound", "-nosplash", "-unattended",
                   "-usefixedtimestep", "-fps=30", "-Deterministic", "-devlog", "-stdout", "-FullStdOutLogOutput"],
                  "capture-motion.log", {}, success="Playtest script finished: PASS")
    if code:
        print("Motion script failed. Its frames stay in", HOOK_OUT)
        return code
    for name in names:
        raw, target = HOOK_OUT / f"XC-{name}_frames", SHOTS / "motion" / name
        frames = sorted(raw.glob("*.png"))
        try:
            check_clip(name, frames)
        except (OSError, ValueError, KeyError, TypeError) as error:
            print(f"{name}: {error}. Its frames stay in {raw}")
            code = 1
            continue
        shutil.rmtree(target, ignore_errors=True)
        target.mkdir(parents=True)
        picks = frames[::max(1, len(frames) // 12)][:12]
        dark = sum(map(is_black, picks))
        sheet(picks, SHOTS / "motion" / f"{name}.jpg", columns=4, width=640)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(CLIP_FPS), "-i",
                        str(raw / "frame_%06d.png"), "-pix_fmt", "yuv420p", "-crf", "17",
                        str(SHOTS / "motion" / f"{name}.mp4")], stdin=subprocess.DEVNULL, check=True)
        for index, frame in enumerate(frames):
            if index % KEPT_EVERY == 0:
                shutil.move(frame, target / frame.name)
        shutil.rmtree(raw, ignore_errors=True)
        if dark:
            print(f"{name}: {dark} of {len(picks)} checked frames are black")
            code = code or 1
        print(f"{name}: {len(frames)} frames")
    return code


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                          check=False).stdout.strip()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ""


def city_inputs():
    """Hash the imported city and shared runtime assets once per build snapshot, independent of checkout location."""
    city = f"Content/{MAP.removeprefix('/Game/')}.umap"
    paths = [ROOT / city, ROOT / "TheWindsOfMurim.uproject", *(ROOT / "Config").rglob("*.ini")]
    detail = ROOT / f"Content/{MAP.removeprefix('/Game/')}_Detail.umap"  # the streaming sublevel with the small props
    if detail.is_file():
        paths.append(detail)
    for folder in ("Shuangjin", "Core", "Materials", "UI", "VFX", "Data",
                   "Environment/Lighting", "Environment/Shuangjin/Motion"):
        base = ROOT / "Content" / folder
        if base.is_dir():
            paths.extend(p for p in base.rglob("*")
                         if p.is_file() and p.suffix.lower() in {".uasset", ".uexp", ".ubulk", ".uptnl", ".json"})
    hashes = {}
    binary_paths = []
    for path in paths:
        name = path.relative_to(ROOT).as_posix()
        if path.suffix.lower() in (".ini", ".uproject"):
            text = path.read_text(encoding="utf-8")  # Normalize checkout line endings.
            raw = clean_engine_config(text) if name == "Config/DefaultEngine.ini" else text.encode()
            hashes[name] = hashlib.sha256(raw).hexdigest()
        else:
            binary_paths.append(path)
    if binary_paths:
        hashes.update(cached_file_sha256(ROOT, binary_paths, reject_lfs_pointer=True))
    manifest = json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()
    return {"mapSha256": hashes[city], "atmosphereSha256": hashes.get("Content/Data/Crossings/Atmosphere.json", ""),
            "cityInputsSha256": hashlib.sha256(b"city-inputs-v1\n" + manifest).hexdigest()}


def game_modules():
    """One hash over every project module the build lists. The clock, weather and camera models live in MurimCore."""
    return compiled.game_modules(ROOT)


def build_facts():
    """Identify the running modules and city even when successive captures come from the same dirty checkout."""
    strip_editor_litter(ROOT)  # an editor that was killed cannot clean up, and its token would mark the build dirty
    # An untracked file only matters in Source, where it compiles into a build that the commit does not contain.
    dirty = git("status", "--porcelain", "--untracked-files=no") or git("status", "--porcelain", "--", "Source")
    return {"commit": git("rev-parse", "HEAD"), "dirty": bool(dirty),
            "gameModuleSha256": game_modules(), **city_inputs()}


def evidence(build, diagnostic=False):
    """What a report of this build may be used for. Refuses an uncommitted build unless the caller asked for a trial."""
    if diagnostic:
        return "diagnostic"
    if build.get("dirty") is not False:
        raise ValueError("the working tree has uncommitted changes, so no commit contains this build. Commit first, or "
                         "take a trial with --diagnostic")
    return "committed build"


def record(picture, raw_meta, view, condition, preset, build, extra=()):
    """One JSON beside each picture: build, pose, time, sky, exposure and ground water, as measured by the game."""
    base, _, control = condition.partition("-")
    game = json.loads(raw_meta.read_text(encoding="utf-8-sig")) if raw_meta.is_file() else {}
    place = game.get("cameraPose", {})
    data = {"file": picture.name, "sha256": digest(picture), "view": view, "condition": base, "control": control or None,
            "preset": game.get("effectivePreset", preset), "size": [game.get("observedBackbufferWidth"),
                                                                    game.get("observedBackbufferHeight")],
            "build": build, "game": game, "exec": list(extra),
            "camera": {k: place.get(k) for k in ("eyeXCm", "eyeYCm", "eyeZCm", "yawDeg", "pitchDeg", "fovDeg")},
            "clock": game.get("clock"), "weather": game.get("weather"),
            **{k: game.get(k) for k in ("ev100", "sunSimDeg", "sunRenderedDeg", "sunLux", "wetness", "puddle",
                                        "lensBlocked", "districtName")}}
    picture.with_suffix(".json").write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")


def check_lamp_frame(game, base, control):
    """A lamp trial must freeze the clock without changing the base schedule or hiding unrelated lights."""
    from tools.shuangjin.engine.audit_evidence import check_lamps

    hour = CONDITIONS[base][0]
    clock = game.get("clock")
    if (not isinstance(clock, dict) or clock.get("paused") is not True
            or clock.get("tickInDay") != round(hour * TICKS_PER_HOUR)):
        raise ValueError("lamp comparison missed the frozen clock")
    t = min(1, max(0, (6.75 - hour) / 1.5, hour - 18))
    weight = game.get("lampWeight")
    if type(weight) not in (float, int) or not math.isclose(weight, t * t * (3 - 2 * t), abs_tol=.0001):
        raise ValueError("lamp schedule changed")
    flags = game["overrides"]
    expected = {"pointLights": True, "spotLights": True, "bloom": control != "nobloom",
                "forcedWeather": True, "scaleFigure": control == "figure",
                "directionalLights": control != "nosun", "fog": control != "nohaze"}
    for key, enabled in expected.items():
        if flags.get(key) is not enabled:
            raise ValueError(f"unexpected {key} during lamp comparison")
    check_lamps(game, control)


def check_controls(flags, base, control):
    """The game must report each control as applied, and none left over from an earlier shot."""
    sprites = {RAIN: "rainHidden", SNOW: "snowHidden"}.get(CONDITIONS[base][3])
    switches = {"figure": ("scaleFigure", True), "nosun": ("directionalLights", False)}
    if sprites:
        switches["nostreaks"] = (sprites, True)
    elif control == "nostreaks":
        raise ValueError(f"no rain or snow to hide at {base}")
    for name, (key, applied) in switches.items():
        wanted = applied if control == name else not applied
        if flags.get(key, None if control == name else wanted) is not wanted:
            raise ValueError(f"{key} is {flags.get(key)} but {control or 'the plain view'} needs {wanted}")


def check_doors(game, view, required=False):
    """The doors the view is named for are fully open in this frame, and no other door is."""
    wanted = set(DOOR_IDS.get(view, ()))
    if "openDoors" not in game and not wanted and not required:
        return
    if "openDoors" not in game:
        raise ValueError("missing openDoors, so the doors are not proved")
    doors = game["openDoors"]
    if not isinstance(doors, list) or not all(isinstance(d, dict) and isinstance(d.get("id"), str) for d in doors):
        raise TypeError("malformed openDoors")
    if {d["id"] for d in doors} != wanted or any(d["open"] != 1 or d["moving"] is not False for d in doors):
        raise ValueError(f"wrong doors open, expected {sorted(wanted) or 'none'}")


def check_diagnostics(game, condition, extra, receivers, *, frozen=()):
    """Refuse a comparison made with a missing override or a different support surface."""
    from tools.shuangjin.engine.audit_evidence import check_rendered_family

    base, _, control = condition.partition("-")
    flags = game.get("overrides", {})
    if not isinstance(flags, dict):
        raise ValueError("malformed diagnostic flags")
    check_controls(flags, base, control)
    # A script that switches fog also records the applied family on its restored, adaptive frames.
    options = [arg for arg in extra if arg.startswith("-MurimFixedEV=") or arg == "-MurimNeutral"]
    try:
        family = check_rendered_family(game, control, options)
    except KeyError as error:
        raise ValueError(f"missing diagnostic {error.args[0]}") from error
    if family is not None and flags.get("fog") is not (control != "nohaze"):
        raise ValueError("fog state disagrees with the requested control")
    if control in LAMP_CONTROLS or base in frozen:
        check_lamp_frame(game, base, control)
    if flags.get("staffLiftCm") != STAFF_LIFTS.get(control) or isinstance(flags.get("staffLiftCm"), bool):
        raise ValueError("unexpected staff lift")
    if control in STAFF_LIFTS:
        if type(flags.get("staffBaseZCm")) not in (int, float):
            raise ValueError("missing staff receiver height")
        floor = flags["staffBaseZCm"] - STAFF_LIFTS[control]
        if not 980 <= floor <= 1020 or abs(floor - receivers.setdefault("staff", floor)) > .1:
            raise ValueError("staff receiver moved")


def _normalize_prepend_scripts(prepend_scripts) -> list[str]:
    if not prepend_scripts:
        return []
    raw_items = [prepend_scripts] if isinstance(prepend_scripts, (str, Path)) else list(prepend_scripts)
    normalized: list[str] = []
    for item in raw_items:
        text = str(item).strip()
        if not text:
            continue
        path = Path(text)
        if path.is_absolute():
            try:
                text = path.relative_to(ROOT).as_posix()
            except ValueError:
                text = path.as_posix()
        else:
            text = text.replace("\\", "/")
        normalized.append(text)
    return normalized


def _valid_condition(condition: object) -> bool:
    if not isinstance(condition, str) or not condition:
        return False
    base, sep, control = condition.partition("-")
    return base in CONDITIONS and (not sep or control in CONTROLS)


def _validate_extra_plan(extra_plan: object) -> list[dict[str, list[str]]]:
    if isinstance(extra_plan, (str, bytes, dict)) or not isinstance(extra_plan, Sequence):
        raise ValueError("extra_plan must be a list of {views, conditions} groups")
    validated: list[dict[str, list[str]]] = []
    for index, group in enumerate(extra_plan):
        if not isinstance(group, dict):
            raise ValueError(f"extra_plan[{index}] must be an object with views and conditions")
        raw_views, raw_conditions = group.get("views"), group.get("conditions")
        if isinstance(raw_views, (str, bytes)) or not isinstance(raw_views, Sequence) or not raw_views:
            raise ValueError(f"extra_plan[{index}].views must be a non-empty list of view names")
        if isinstance(raw_conditions, (str, bytes)) or not isinstance(raw_conditions, Sequence) or not raw_conditions:
            raise ValueError(f"extra_plan[{index}].conditions must be a non-empty list of conditions")
        resolved_views: list[str] = []
        for raw_view in raw_views:
            if not isinstance(raw_view, str) or not raw_view.strip():
                raise ValueError(f"extra_plan[{index}].views must contain non-empty strings")
            try:
                chosen = select(raw_view.strip())
            except SystemExit as exc:
                raise ValueError(str(exc)) from exc
            for view_name in chosen:
                if view_name not in resolved_views:
                    resolved_views.append(view_name)
        resolved_conditions: list[str] = []
        for raw_cond in raw_conditions:
            if not _valid_condition(raw_cond):
                raise ValueError(
                    f"extra_plan[{index}]: unknown condition {raw_cond!r}. "
                    f"Known: {', '.join(CONDITIONS)}, each with -{', -'.join(CONTROLS)}"
                )
            if raw_cond not in resolved_conditions:
                resolved_conditions.append(raw_cond)
        validated.append({"views": resolved_views, "conditions": resolved_conditions})
    return validated


def _load_extra_plan(parser: argparse.ArgumentParser, raw_path: str) -> list[dict[str, list[str]]]:
    if not raw_path:
        return []
    candidate = Path(raw_path)
    if not candidate.is_file() and not candidate.is_absolute():
        alt = ROOT / raw_path
        if alt.is_file():
            candidate = alt
    try:
        data = json.loads(candidate.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        parser.error(f"invalid --extra-plan {raw_path}: {exc}")
    try:
        return _validate_extra_plan(data)
    except ValueError as exc:
        parser.error(f"invalid --extra-plan {raw_path}: {exc}")


def _plan_groups(views, conditions, extra_plan=()) -> list[tuple[list[str], list[str]]]:
    """Build ordered, deduplicated (views, conditions) groups across primary and extra_plan."""
    raw_groups = [(list(dict.fromkeys(views)), list(dict.fromkeys(conditions)))]
    for group in _validate_extra_plan(extra_plan):
        raw_groups.append((group["views"], group["conditions"]))
    seen: set[tuple[str, str]] = set()
    planned: list[tuple[list[str], list[str]]] = []
    for group_views, group_conditions in raw_groups:
        buckets: dict[tuple[str, ...], list[str]] = {}
        for cond in group_conditions:
            fresh = tuple(v for v in group_views if (v, cond) not in seen)
            if not fresh:
                continue
            for v in fresh:
                seen.add((v, cond))
            buckets.setdefault(fresh, []).append(cond)
        for view_tuple, cond_list in buckets.items():
            planned.append((list(view_tuple), cond_list))
    return planned


def _write_capture_scripts(planned, preset, frozen):
    paths, script_ids = [], {}
    index = 0
    for group_views, group_conditions in planned:
        for some, batch in split_batches(group_views, group_conditions, preset, frozen):
            path = ROOT / f"Saved/Crossings/scripts/run_{index}.json"
            write(path, script(f"XC-run-{index}", some, batch, preset, frozen=frozen))
            paths.append(path.relative_to(ROOT).as_posix())
            script_ids.update({(v, c): f"XC-run-{index}" for c in batch for v in some})
            index += 1
    expected = [(v, c) for group_views, group_conditions in planned for c in group_conditions for v in group_views]
    return paths, script_ids, expected


def _promote_stills(expected, script_ids, preset, label, width, height, run_id, extra, frozen, build, folder):
    from recover import check_still

    done, receivers = [], {}
    for view, condition in expected:
        taken = HOOK_OUT / shot_name(view, condition, preset)
        meta = taken.with_suffix(".meta.json")
        try:
            game = json.loads(meta.read_text(encoding="utf-8-sig"))
            check_still(taken, game, script_ids[view, condition], view, condition, label, width, height,
                        editor_run=run_id)
            check_diagnostics(game, condition, extra, receivers, frozen=frozen)
            if "openDoors" in game:
                check_doors(game, view)
            elif view in DOOR_IDS:  # The script asserted the doors, but the audit needs them in the frame's record.
                print(f"{taken.name}: this build does not report its doors. Diagnostic only, the audit will block it.")
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
            print(f"{taken.name}: {error}")
            continue
        done.append(taken.replace(folder / f"{view}__{condition}.png"))
        record(done[-1], meta, view, condition, preset, build, extra)
    return done


def capture(views, conditions, preset, extra, prepend_scripts=(), extra_plan=(), run_id=None):
    if run_id is not None and (not isinstance(run_id, str) or not RUN_ID_RE.fullmatch(run_id)):
        raise ValueError("run_id must be 32 lowercase hexadecimal characters")
    label, width, height = PRESETS[preset]
    planned = _plan_groups(views, conditions, extra_plan)
    all_conditions = list(dict.fromkeys(c for _, group_conditions in planned for c in group_conditions))
    frozen = lamp_trials(all_conditions)
    folder = SHOTS / preset
    if extra:
        # Never replace an adaptive image with a diagnostic of the same name.
        tag = hashlib.sha256(json.dumps(extra).encode()).hexdigest()[:12]
        folder = SHOTS / "diagnostics" / tag / preset
    paths, script_ids, expected = _write_capture_scripts(planned, preset, frozen)
    for view, condition in expected:
        raw = HOOK_OUT / shot_name(view, condition, preset)
        raw.unlink(missing_ok=True)
        raw.with_suffix(".meta.json").unlink(missing_ok=True)
        (folder / f"{view}__{condition}.png").unlink(missing_ok=True)
        (folder / f"{view}__{condition}.json").unlink(missing_ok=True)
    batch_file = ROOT / "Saved/Crossings/scripts/batch.json"
    batch_file.unlink(missing_ok=True)
    prepended = _normalize_prepend_scripts(prepend_scripts)
    batch_paths = [*prepended, *paths]
    source = f"-PlaytestScript={batch_paths[0]}"
    if len(batch_paths) > 1:
        write(batch_file, {"schemaVersion": 1, "scripts": batch_paths})
        source = "-PlaytestBatch=Saved/Crossings/scripts/batch.json"
    build = build_facts()
    write(ROOT / "Saved/Crossings/build.json", build)
    active_run_id = run_id or uuid.uuid4().hex
    settings = f"Saved/Playtest/crossings_{preset}.ini"
    start_on_the_right(ROOT / settings)
    code = launch([MAP, "-game", source, "-ForceSeed=20260101",
                   f"-MurimPlaytestIni={settings}", "-RenderOffscreen",
                   "-MurimNoCursorWarp", "-Windowed", f"-ResX={width}", f"-ResY={height}", "-ForceRes", "-nosound",
                   "-nosplash", "-unattended", "-usefixedtimestep", "-fps=30", "-Deterministic", "-devlog", "-stdout",
                   "-FullStdOutLogOutput", f"-PlaytestRunId={active_run_id}", *extra],
                  f"capture-{preset}.log", {}, success="Playtest script finished: PASS")
    folder.mkdir(parents=True, exist_ok=True)
    if code or build != build_facts():
        print("Capture failed or build changed during the run. Raw evidence remains in", HOOK_OUT)
        return code or 1
    log = (ROOT / f"Saved/Crossings/logs/capture-{preset}.log").read_text(encoding="utf-8", errors="replace")
    completed_scripts = log.count("Playtest script finished: PASS") + log.count("Playtest script finished: FAIL")
    if f"Load map complete {MAP}" not in log or (len(batch_paths) > 1 and completed_scripts < len(batch_paths)):
        print(
            f"Incorrect map or incomplete batch ({completed_scripts} of {len(batch_paths)} scripts completed). "
            f"Raw evidence remains in {HOOK_OUT}"
        )
        return 1
    had_script_failure = "Playtest script finished: FAIL" in log
    if had_script_failure and not prepended:
        print("Incorrect map or failed in-game assertion. Raw evidence remains in", HOOK_OUT)
        return 1
    done = _promote_stills(expected, script_ids, preset, label, width, height, active_run_id, extra, frozen, build, folder)
    print(f"{len(done)} of {len(expected)} captures in {folder.relative_to(ROOT)}")
    if frozen:
        if done and len(done) == len(expected):
            # Keep each view in one column for the five-pose matrix. A failed image would shift every later row.
            tag = "-".join(sorted(frozen))
            sheet(done, folder.parent / f"sheet-lamps-{tag}-{preset}.jpg", columns=max(1, min(5, len(views))))
    elif done:
        sheet(done, folder.parent / f"sheet-{preset}.jpg")
    if had_script_failure:
        return 1
    return code or (0 if len(done) == len(expected) else 1)


RESUME_VIEWS = 45  # per launch. An interruption costs at most this many frames.


def resume(views, conditions, presets, extra):
    """Take only the frames that this build still lacks. Stops at the first failed launch. Run it again to go on.

    Frames of a changed working tree count only while the tree is still changed. They stay diagnostic.
    """
    from concurrent.futures import ThreadPoolExecutor

    from tools.shuangjin.engine import audit_evidence as audit
    if fault := compiled.stale(ROOT):  # with every frame ready no game starts, and run.launch would never ask
        print(f"[SJX] refusing to resume: {fault}")
        return 1
    build = build_facts()
    if not all(build.get(key) for key in audit.BUILD_KEYS):
        print("missing build provenance")
        return 1
    if build["dirty"]:
        print("DIAGNOSTIC ONLY: the working tree has uncommitted changes, so these frames cannot be release evidence")
    identity = {key: build[key] for key in audit.BUILD_KEYS}
    for preset in presets:
        for condition in conditions:
            def ready(view):
                row = audit.inspect(SHOTS, identity, "editor-offscreen", preset, view, condition, extra)
                return row["status"] == "READY" and (build["dirty"] or not row["dirtyAtCapture"])

            with ThreadPoolExecutor(4) as pool:
                missing = [view for view, ok in zip(views, pool.map(ready, views)) if not ok]
            print(f"{preset} {condition}: {len(views) - len(missing)} of {len(views)} ready", flush=True)
            for start in range(0, len(missing), RESUME_VIEWS):
                code = capture(missing[start:start + RESUME_VIEWS], [condition], preset, extra)
                if code:
                    print("Stopped. Finished frames are kept. Fix the cause and run the same command again.")
                    return code
    return 0


def arguments():
    """The parsed command line, and the parser for later complaints."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--views", default="SJ-01,SJ-03")
    parser.add_argument("--conditions", default="rain,noon",
                        help="comma-separated times and weather, optionally suffixed with one of "
                             + ", ".join(CONTROLS))
    parser.add_argument("--preset", choices=[*PRESETS, "both"], default="epic", help="both only with --resume")
    parser.add_argument("--resume", action="store_true", help="take only frames this build lacks, in short launches")
    parser.add_argument("--port-sheet", action="store_true", help="board the v0.2.0 port baselines beside their new views")
    parser.add_argument("--exec", default="", help="console commands run at start, comma separated, for diagnosis")
    parser.add_argument("--fixed-ev", type=float, help="hold exposure for a diagnostic comparison")
    parser.add_argument("--neutral", action="store_true", help="diagnostic lighting-only material override")
    parser.add_argument("--sheet", action="store_true")
    parser.add_argument("--motion", metavar="CLIPS", help=f"record short frame sequences: all, or {', '.join(CLIPS)}")
    parser.add_argument("--boards", metavar="LABEL", help="only build one contact sheet per condition, named by LABEL")
    parser.add_argument("--write-scripts", action="store_true")
    parser.add_argument("--prepend-script", default="",
                        help="playtest script path (or comma-separated paths) to run first in the same batch launch")
    parser.add_argument("--extra-plan", default="",
                        help="JSON file listing additional {views, conditions} capture groups for the same batch")
    parser.add_argument("--run-id", default="",
                        help="32 lowercase hex run ID to bind -PlaytestRunId and sidecar validation")
    args = parser.parse_args()
    if args.preset == "both" and not args.resume:
        parser.error("--preset both needs --resume")
    if args.prepend_script and args.resume:
        parser.error("--prepend-script cannot be combined with --resume")
    if args.extra_plan and args.resume:
        parser.error("--extra-plan cannot be combined with --resume")
    if args.run_id and not RUN_ID_RE.fullmatch(args.run_id):
        parser.error("--run-id must be 32 lowercase hexadecimal characters")
    return parser, args


def lighting(parser, args):
    """(conditions, extra engine arguments) that the command line asks for."""
    conditions = [c for c in args.conditions.split(",") if c]
    unknown = [c for c in conditions if not _valid_condition(c)]
    if unknown:
        parser.error(f"unknown condition {unknown}. Known: {', '.join(CONDITIONS)}, each with -{', -'.join(CONTROLS)}")
    if not conditions or len(set(conditions)) != len(conditions):
        parser.error("provide distinct, non-empty conditions")
    extra = [f"-ExecCmds={args.exec}"] if args.exec else []
    if args.fixed_ev is not None:
        if not -10 <= args.fixed_ev <= 20:
            parser.error("fixed EV100 must be between -10 and 20")
        extra.append(f"-MurimFixedEV={args.fixed_ev:.6f}")
    if args.neutral:
        extra.append("-MurimNeutral")
    return conditions, extra


def main():
    parser, args = arguments()
    if args.port_sheet:
        return port_sheet(args.preset)
    if args.write_scripts:
        write_scripts()
        return 0
    if not (args.boards or args.sheet) and not map_is_inspected():
        print("[SJX] refusing to capture: the map on disk has not passed run.py inspect")
        return 1
    if args.motion:
        return motion(list(CLIPS) if args.motion == "all" else args.motion.split(","))
    if args.boards:
        condition_sheets(args.boards, args.preset)
        return 0
    if args.sheet:
        sheet(sorted((SHOTS / args.preset).glob("*.png"), key=lambda p: p.stat().st_mtime), SHOTS / f"sheet-{args.preset}.jpg")
        return 0
    conditions, extra = lighting(parser, args)
    if args.resume:
        if lamp_trials(conditions):
            parser.error("lamp comparisons share a held clock, take them without --resume")
        return resume(select(args.views), conditions, list(PRESETS) if args.preset == "both" else [args.preset], extra)
    prepend = [p.strip() for p in args.prepend_script.split(",") if p.strip()]
    extra_plan = _load_extra_plan(parser, args.extra_plan)
    kwargs = {}
    if prepend:
        kwargs["prepend_scripts"] = prepend
    if extra_plan:
        kwargs["extra_plan"] = extra_plan
    if args.run_id:
        kwargs["run_id"] = args.run_id
    return capture(select(args.views), conditions, args.preset, extra, **kwargs)


if __name__ == "__main__":
    raise SystemExit(main())
