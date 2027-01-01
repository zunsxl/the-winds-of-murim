"""T-ART-22 · pictures of every resident in the city, by day and by night, on Epic and Low. Safe to stop and repeat.

  python -B -m tools.shuangjin.residents.capture                      everything this build still lacks
  python -B -m tools.shuangjin.residents.capture --ids 10,19,24       only these people
  python -B -m tools.shuangjin.residents.capture --presets epic --conditions noon --views portrait,figure
  python -B -m tools.shuangjin.residents.capture --rain               adds portrait and figure in the rain on Epic
  python -B -m tools.shuangjin.residents.capture --dry-run            cameras and launches, no game
  python -B -m tools.shuangjin.residents.capture --trial              places and light only: face shapes off, own folder
  python -B -m tools.shuangjin.residents.capture --sheets             contact sheets and manifest from what is there

Pictures land in Saved/Residents/captures/<preset>/<NN>_<Key>/<view>__<condition>.png, each with a .json record.

Two lenses. `play` is the game's 75 degrees and shows people as the player sees them. `face` is 24 degrees from 2 m, set
with the engine's own `fov` command at start, because a face at 2 m is only 190 pixels tall through the 75 degree lens.
The record holds the lens that the game reports, and a picture with another lens is refused.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import uuid
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from tools.shuangjin.engine import capture as city_capture  # noqa: E402
from tools.shuangjin.engine import solids  # noqa: E402
from tools.shuangjin.engine.run import ERROR_MARKS  # noqa: E402
from tools.shuangjin.residents import city  # noqa: E402
from tools.shuangjin.residents.survey import bodies, turned  # noqa: E402
from tools.ue_import import import_residents as importer  # noqa: E402

DATA = ROOT / "Content/Data/Residents.json"
ASSETS = ROOT / "Content/Characters/Residents"
OUT = ROOT / "Saved/Residents/captures"
LOOK_OUT = ROOT / "Saved/Residents/looks"
TRIAL = False  # the separate light study has no face shapes
SCRIPTS = ROOT / "Saved/Residents/scripts"
LOGS = ROOT / "Saved/Crossings/logs"
CAMERAS = ROOT / "Saved/Residents/cameras.json"
LENSES = {"play": 75., "face": 24.}
CAMERA_RULES = 7  # count up when `camera` changes, so that kept cameras are searched again
SEEN_CM = 12000.  # beyond this a person is under 25 pixels tall and carries no judgement
DARK_FACE = 40  # brightness out of 255 below which a face cannot be judged
HEAD_CM = 23.  # chin to crown
EYES = {  # blink, look to the person's own right, look up
    "open": (0, 0, 0), "half": (.5, 0, 0), "closed": (1, 0, 0), "left": (0, -25, 0), "right": (0, 25, 0),
    "up": (0, 0, 18), "down": (0, 0, -18)}
# cm from the lens to the centre of the extended mesh bounds, a pair across each change of version.
LOD_PAIRS = {0: ((780, 820), (1550, 1650)), 3: ((1550, 1650), (2350, 2450)), 24: ((780, 820), (3100, 3300))}
LODS = tuple(sorted({cm for pairs in LOD_PAIRS.values() for pair in pairs for cm in pair}))
PARTNER = {a: b for pairs in LOD_PAIRS.values() for one, two in pairs for a, b in ((one, two), (two, one))}
PAIRED_VIEWS = {f"lod{a}": f"lod{b}" for a, b in PARTNER.items() if a < b}
FRONT = tuple(s * a for a in (0, 12, 25, 40, 60, 80, 100, 120, 150, 180) for s in ((1, -1) if 0 < a < 180 else (1,)))
VIEWS = {  # lens, cm from the person, lens height, aim height as a share of the body, angles to try from the front
    "portrait": ("face", 200, None, None, (0, 8, -8, 16, -16, 25, -25)),
    "figure": ("play", 450, 150, .52, (0, 12, -12, 25, -25, 40, -40, 55, -55, 75, -75)),
    "back": ("play", 300, 150, .55, (145, -145, 130, -130, 160, -160, 180, 115, -115, 100, -100)),
    "shoulder": ("play", 200, 158, .8, (0, 12, -12, 25, -25, 40, -40)),
    "left": ("play", 200, 158, .8, (30, 26, 34, 22, 38, 42)),  # the player walks round to either side
    "right": ("play", 200, 158, .8, (-30, -26, -34, -22, -38, -42)),
    **{f"lod{cm}": ("play", cm, 150, .55, FRONT) for cm in LODS},
    "level": ("play", 800, 150, .52, FRONT),  # one fixed camera for all three detail levels, forced one after the other
}
LEVELS = {f"level{n}": n for n in (0, 1, 2)}
# Views that borrow the camera of another one.
CAMERA_OF = {**{f"eyes-{k}": "portrait" for k in EYES}, **{k: "level" for k in LEVELS}, "shoulder-closed": "shoulder"}
NARROW = {"figure": (400, 350, 300), "back": (220,), "level": (700, 600, 500, 400, 320)}  # cm, where the usual distance ends in a wall
# Set by hand where a picture showed what the sight lines miss: (view, id) -> (distance, angle from the front).
HAND = {("level", 1): (800, 40), ("lod780", 1): (780, 40), ("lod820", 1): (820, 40),  # beyond the den corner
        ("figure", 3): (450, -25),   # the corner of the quay hides the blade of the adze
        ("figure", 15): (450, 55),   # at 40 degrees the stone rail hides the toes and the foot of the staff
        ("figure", 22): (450, -12),  # straight in front, a post of the shrine cuts the frame
        ("lod1550", 4): (1550, 86), ("lod1650", 4): (1650, 86),       # clear the handle of the capstan
        ("lod1550", 14): (1550, 55), ("lod1650", 14): (1650, 55),    # keep the stair rail below both soles
        ("lod1550", 16): (1550, -10), ("lod1650", 16): (1650, -10),  # between the maple and a rain barrel
        ("lod1550", 21): (1550, 2), ("lod1650", 21): (1650, 2),      # leave space between the eave and the shoes
        ("lod3100", 24): (3100, -162), ("lod3300", 24): (3300, -162)}  # between the bamboo and the cottage roof
GROUPS = {"portrait": ["portrait"], "eyes": [f"eyes-{k}" for k in EYES], "figure": ["figure"], "back": ["back"],
          "shoulder": ["shoulder"], "sides": ["left", "right"], "closed": ["shoulder-closed"], "lod": [f"lod{cm}" for cm in LODS], "levels": list(LEVELS)}
NOON_ONLY = ("eyes", "lod", "back", "closed", "levels")
MAY_LACK = ("lod", "left", "right")  # distances and sides that a room does not have. Any other view without a camera fails the run
RAIN_VIEWS = ("portrait", "figure")
LOW_VIEWS = ("portrait", "eyes", "figure")
LOW_EYES = ("eyes-closed", "eyes-left")  # Low starts one detail level lower, so its lids and eyes need their own proof
STAGES = (("epic", ("portrait", "eyes")), ("epic", ("figure", "shoulder", "sides", "closed", "back")),
          ("epic", ("lod", "levels")), ("low", LOW_VIEWS))
PEOPLE_PER_LAUNCH, PEOPLE_PER_SCRIPT = 24, 6
LOOK_STEPS_PER_SCRIPT = 512
UPSCALE = {"upscaler": "TSR", "renderScale": 100.0, "sharpness": 0.35}
NEXT_FRAMES, FACE_FRAMES, LEVEL_FRAMES = 45, 16, 30  # settling after a new angle, eye pose or level


# ---- cameras -------------------------------------------------------------------------------------------------------

def aim(eye, target):
    gap = np.asarray(target, float) - eye
    return math.degrees(math.atan2(gap[1], gap[0])), math.degrees(math.atan2(gap[2], math.hypot(gap[0], gap[1])))


def distances(number):
    """The distance views of one person."""
    return [f"lod{cm}" for pair in LOD_PAIRS.get(number, LOD_PAIRS[0]) for cm in pair]


def others_in_front(eye, target, others):
    """Another person on the line of sight."""
    line = np.asarray(target[:2]) - eye[:2]
    for other in others:
        away = np.asarray(other["feetCm"][:2], float) - eye[:2]
        along = float(away @ line) / float(line @ line)
        if 0 <= along < 1 and abs(other["feetCm"][2] - target[2]) < 300 and np.linalg.norm(away - along * line) < 45:
            return other["key"]
    return None


def camera(name, row, body, others=()):
    """The first clear pose for one view: {"pose", "sideDeg", "lens"}, or {"missing": why}. A distance on one side of a
    level change takes the side from which its partner is clear too, so that only the distance differs."""
    lens, reach, _, _, angles = VIEWS[name]
    hand = HAND.get((name, row["id"]))
    why = "no angle was tried"
    for far, side in [hand] if hand else [(far, side) for far in (reach, *NARROW.get(name, ())) for side in angles]:
        found = pose_at(name, far, side, row, body, others)
        if "missing" not in found and name.startswith("lod"):
            other = pose_at(name, PARTNER[far], side, row, body, others)
            found = other if "missing" in other else found
        if "missing" not in found:
            return found
        why = found["missing"]
    return {"missing": why, "lens": lens}


@lru_cache(None)
def level_centres():
    """The renderer measures distance to the extended box, which can sit behind the feet by 36 cm.

    The importer records its centre *before* extension. Turn the mesh from +Y to actor +X
    just as MurimResidentActor does. Keep the aiming point on the person, not a long tool.
    """
    centres = {}
    for entry in json.loads(importer.GAME.read_text(encoding="utf-8"))["residents"]:
        extra = entry["widenedCm"]
        x, y, z = [v + (p - n) / 2 for v, p, n in zip(entry["centreCm"], extra["positive"], extra["negative"])]
        centres[entry["key"]] = [y, -x, z]
    return centres


def pose_at(name, far, side, row, body, others):
    """One pose, checked against what is drawn."""
    lens, _, high, share, _ = VIEWS[name]
    feet, tall = np.asarray(row["feetCm"], float), body["maxCm"][2]
    face = turned([body["eyeCm"]], row)[0]
    middle = feet + (0, 0, tall / 2)
    centre = face if name == "portrait" else feet
    target = face - (0, 0, 3) if name == "portrait" else feet + (0, 0, tall * share)
    a = math.radians(row["yawDeg"] + side)
    z = face[2] if name == "portrait" else feet[2] + high
    reference = face if name == "portrait" else middle
    flat = far
    if name.startswith("lod"):
        reference = centre = turned([level_centres()[row["key"]]], row)[0]
        flat = math.sqrt(far ** 2 - (z - reference[2]) ** 2)
    eye = np.array([centre[0] + math.cos(a) * flat, centre[1] + math.sin(a) * flat, z])
    yaw, pitch = aim(eye, target)
    wide = 24. * np.array([-math.sin(a), math.cos(a), 0])
    see = [face, face + wide - (0, 0, 8), face - wide - (0, 0, 8)]
    if name != "portrait":
        see += [middle, middle + wide, middle - wide]
    if name not in ("portrait", "shoulder", "left", "right"):
        hand = wide * 1.4 + (0, 0, 95)
        see += [feet + (0, 0, 10), feet + hand, feet + hand * (-1, -1, 1), feet + wide * .7 + (0, 0, 10),
                feet - wide * .7 + (0, 0, 10)]
    wall = others_in_front(eye, face, others) or next(
        (hit for hit in (city.blocked(eye, p, skip=30) for p in see) if hit), None)
    if wall:
        return {"missing": f"{wall} stands in the way"}
    if solid := lens_in(name, eye, yaw, pitch):
        return {"missing": f"lens in {solid}"}
    return {"pose": [round(float(v), 2) for v in (*eye, yaw, pitch)], "sideDeg": side, "lens": lens,
            "farCm": round(float(np.linalg.norm(eye - reference)), 1)}


def lens_in(name, eye, yaw, pitch):
    """The piece that the lens touches, by the rule of solids.py, or None."""
    rows, low, high = city.placed()
    point, reach = solids.lens(name, *eye, yaw, pitch), solids.NEAR_CM + 5
    for index in np.flatnonzero(((low < eye + reach) & (high > eye - reach)).all(1)):
        row = rows[index]
        if city.is_solid(row) and solids.penetrated([point], *city.piece(row)):
            return row["mesh"]
    return None


def _camera(job):
    return camera(*job)


def cameras(rows, views=None):
    """{id: {view: camera}}, kept on disk per place, because a search takes seconds."""
    store = CAMERAS
    rules = hashlib.sha256(json.dumps([VIEWS, NARROW, sorted(LOD_PAIRS.items()), sorted(map(str, HAND.items())), city_seal(), CAMERA_RULES]).encode()).hexdigest()
    people = bodies()
    kept = json.loads(store.read_text(encoding="utf-8")) if store.is_file() else {}
    kept = kept.get("rows", {}) if kept.get("seal") == rules else {}
    cast = json.loads(DATA.read_text(encoding="utf-8"))["residents"]
    # Even an actor beyond 18 m can hide the watchman on his 33 m approach. Include them in the cache key too.
    beside = {r["id"]: [{"key": o["key"], "feetCm": o["feetCm"]} for o in cast if o["id"] != r["id"]] for r in rows}
    keys = {r["id"]: json.dumps([r["feetCm"], r["yawDeg"], people[r["key"]]["eyeCm"],
                                 people[r["key"]]["maxCm"][2], level_centres()[r["key"]], beside[r["id"]]]) for r in rows}
    jobs = [(name, r, people[r["key"]], beside[r["id"]]) for r in rows for name in VIEWS
            if (views is None or name in views) and name not in kept.get(keys[r["id"]], {})
            and (not name.startswith("lod") or name in distances(r["id"]))]
    if jobs:
        with ProcessPoolExecutor(min(10, len(jobs))) as pool:
            for (name, row, *_), found in zip(jobs, pool.map(_camera, jobs)):
                kept.setdefault(keys[row["id"]], {})[name] = found
        store.parent.mkdir(parents=True, exist_ok=True)
        store.write_text(json.dumps({"seal": rules, "rows": kept}), encoding="utf-8")
    return {r["id"]: kept[keys[r["id"]]] for r in rows}


# ---- what a picture was made from ----------------------------------------------------------------------------------

@lru_cache(None)
def city_seal():
    files = sorted((ROOT / "Staging/Crossings/Placements").glob("*.json"))
    return hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest()


def city_files():
    """What capture.city_inputs() hashes for the city, without Residents.json: places are sealed per picture, so that one
    moved person does not cost everybody's pictures."""
    paths = [ROOT / "TheWindsOfMurim.uproject", *(ROOT / "Config").rglob("*.ini"),
             *(ROOT / "Content/Maps").glob("L_ShuangjinCrossings*.umap")]
    for name in ("Shuangjin", "Core", "Materials", "UI", "VFX", "Data", "Environment/Lighting", "Environment/Shuangjin/Motion"):
        paths += [p for p in (ROOT / "Content" / name).rglob("*")
                  if p.is_file() and p.suffix.lower() in {".uasset", ".uexp", ".ubulk", ".uptnl", ".json"} and p != DATA]
    return paths


def hashed(paths):
    from tools.shuangjin.engine.run import cached_file_sha256, clean_engine_config
    text = [p for p in paths if p.suffix.lower() in (".ini", ".uproject")]
    out = {}
    for path in text:  # the editor adds a token of its own to DefaultEngine.ini, and checkouts differ in line endings
        words = path.read_text(encoding="utf-8")
        words = clean_engine_config(words) if path.name == "DefaultEngine.ini" else words.encode()
        out[path.relative_to(ROOT).as_posix()] = hashlib.sha256(words).hexdigest()
    rest = [p for p in paths if p not in set(text)]
    return out | (cached_file_sha256(ROOT, rest, reject_lfs_pointer=True) if rest else {})


def build_inputs():
    """The parts of the build that every picture shares."""
    shared = [p for name in ("Surfaces", "Textures") for p in sorted((ASSETS / name).rglob("*.uasset"))]
    return {"commit": city_capture.git("rev-parse", "HEAD"), "gameModuleSha256": city_capture.game_modules(),
            "citySha256": seal(hashed(city_files())), "sharedSha256": seal(hashed(shared))}


def people_seals(rows):
    """{id: hash of one person's own mesh, clips and materials}, or None where a part has not been imported."""
    files = {r["id"]: sorted((ASSETS / r["key"]).rglob("*.uasset")) for r in rows}
    hashes = hashed([p for part in files.values() for p in part])
    out = {}
    for row in rows:
        mine = {p.relative_to(ROOT).as_posix(): None for p in files[row["id"]]}
        name = f"{row['id']:02d}_{row['key']}"
        whole = all((ASSETS / row["key"] / f"{part}.uasset").is_file()
                    for part in (f"SK_SJ2_{name}", f"A_SJ2_{name}_Idle"))
        out[row["id"]] = seal({p: hashes[p] for p in mine}) if whole else None
    return out


def same_build(one, two):
    """A commit that touches no input does not change a picture."""
    return {k: v for k, v in one.items() if k != "commit"} == {k: v for k, v in two.items() if k != "commit"}


def seal(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def how(shot):
    """Hour, date, sky, size and waits as they are sent to the game. A name such as "noon" may come to mean another hour."""
    return [city_capture.CONDITIONS[shot["condition"]], city_capture.TICKS_PER_HOUR, city_capture.PRESETS[shot["preset"]],
            city_capture.settle_light({}, city_capture.FIRST_SETTLE_FRAMES), city_capture.SETTLE_FRAMES,
            NEXT_FRAMES, FACE_FRAMES, LEVEL_FRAMES, *UPSCALE.values()]


def on_disk():
    return json.loads(DATA.read_text(encoding="utf-8"))["residents"]


def in_picture(pose, lens, rows):
    """The people whom a camera can have in its picture, walls not counted, so rather one too many."""
    x, y = pose[:2]
    half = LENSES[lens] / 2 + 6
    out = []
    for row in rows:
        gap = (row["feetCm"][0] - x, row["feetCm"][1] - y)
        side = math.degrees(math.atan2(gap[1], gap[0])) - pose[3]
        if math.hypot(*gap) < 150 or (math.hypot(*gap) < SEEN_CM and abs(math.remainder(side, 360)) < half):
            out.append(row)
    return out


def frame_seal(shot, build, seals, cast):
    """Changes with anything that can change the picture: game, city, shared surfaces, the people in it, their places and
    the way it is taken. `cast` is everybody in Residents.json."""
    seen = [[{k: r[k] for k in ("id", "feetCm", "yawDeg", "eyes", "contactShadow")}, seals[r["id"]]]
            for r in in_picture(shot["pose"], shot["lens"], cast)]
    inputs = [{k: v for k, v in build.items() if k != "commit"}, seen, shot["id"], shot["pose"], LENSES[shot["lens"]],
              shot["preset"], shot["condition"], face(shot), LEVELS.get(shot["view"], -1), how(shot)]
    if "look" in shot:
        inputs.extend((shot["look"], shot["view"], shot["row"], seals[shot["id"]]))
    return seal(inputs)


def face(shot):
    return EYES["closed"] if shot["view"] == "shoulder-closed" else EYES.get(shot["view"].removeprefix("eyes-"), EYES["open"])


def expected_level(shot):
    """The import distances assume 75 degrees and 16:9. A narrower lens makes a person look nearer."""
    if shot["view"] in LEVELS:
        return LEVELS[shot["view"]]
    cm = shot["farCm"] * math.tan(math.radians(LENSES[shot["lens"]] / 2)) / math.tan(importer.LENS[0] / 2)
    switches = importer.FARTHER.get(shot["id"], importer.SWITCH)
    return min(2, int(shot["preset"] == "low") + sum(cm >= at for at in switches))


def look_slots(look):
    """The mesh holds linear RGB, while Looks.json gives the three dyes in sRGB."""
    def linear(byte):
        c = byte / 255
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4

    rgb = [linear(b) for key in ("main", "layer", "trim") for b in bytes.fromhex(look[key])]
    return [*rgb, look["hair"], look["weather"], look["wear"], look["carry"], 0 if look["id"] <= 24 else look["model"]]


def check_look(look, state):
    if type(state.get("lookId")) is not int or state["lookId"] != look["id"] or state["id"] != look["model"]:
        raise ValueError(f"expected look {look['id']} on model {look['model']}, saw {state.get('lookId')} on {state['id']}")
    slots = state.get("lookSlots")
    if not isinstance(slots, list) or len(slots) != 14:
        raise ValueError("missing material readback for slots 12 to 25")
    values = [("heightScale", state.get("heightScale"), look["height"] / 100)]
    values += [(f"slot {i}", v, wanted) for i, (v, wanted) in enumerate(zip(slots, look_slots(look), strict=True), 12)]
    for name, value, wanted in values:
        if type(value) not in (int, float) or not math.isclose(value, wanted, abs_tol=1e-6):
            raise ValueError(f"resident {name} is {value!r}, expected {wanted!r}")


def check_resident(shot, game):
    """Check both a fresh sidecar and one being reused. The far mesh has no eye or lid shapes."""
    if game.get("captureMethod") not in ("playerViewport", "offscreenViewport"):
        raise ValueError("no resident viewport capture")
    state = game.get("resident")
    if not isinstance(state, dict):
        raise ValueError("no resident pose")
    level = expected_level(shot)
    wanted = {"id": shot["id"], "held": True, "forcedLod": LEVELS.get(shot["view"], -1),
              "lod": level, "garmentLod": level, "shapesMatch": level < 2 and not TRIAL}
    for key, value in wanted.items():
        if type(state.get(key)) is not type(value) or state[key] != value:
            raise ValueError(f"resident {key} is {state.get(key)!r}, expected {value!r}")
    if "look" in shot:
        check_look(shot["look"], state)
    for key, value in zip(("blink", "lookYawDeg", "lookPitchDeg"), face(shot)):
        if type(state.get(key)) not in (int, float) or not math.isclose(state[key], value, abs_tol=.001):
            raise ValueError(f"resident {key} is {state.get(key)!r}, expected {value!r}")


# ---- the shot list -------------------------------------------------------------------------------------------------

def shot_list(rows, found, presets, conditions, groups, rain=False):
    out, missing = [], []
    for preset in presets:
        todo = [*conditions, *(["rainnoon"] if rain and preset == "epic" and "rainnoon" not in conditions else [])]
        for row in rows:
            for condition in todo:
                for group in groups:
                    if preset == "low" and group not in LOW_VIEWS:
                        continue
                    if (group in NOON_ONLY and condition != "noon") or (condition == "rainnoon" and group not in RAIN_VIEWS):
                        continue
                    for view in (LOW_EYES if preset == "low" and group == "eyes" else
                                 distances(row["id"]) if group == "lod" else GROUPS[group]):
                        cam = found[row["id"]][CAMERA_OF.get(view, view)]
                        if "missing" in cam:
                            missing.append((row["id"], view, cam["missing"]))
                            continue
                        out.append({"id": row["id"], "key": row["key"], "row": row, "view": view, "condition": condition,
                                    "preset": preset, **cam})
    return out, sorted(set(missing))


def folder(shot):
    if "look" in shot:
        return LOOK_OUT / shot["preset"] / f"{shot['look']['id']:03d}"
    return OUT / shot["preset"] / f"{shot['id']:02d}_{shot['key']}"


def raw_name(shot):
    if "look" in shot:
        return f"XL-{shot['preset']}-{shot['look']['id']:03d}-{shot['view']}__{shot['condition']}.png"
    return f"XR-{shot['preset']}-{shot['id']:02d}-{shot['view']}__{shot['condition']}.png"


def look_label(shot, run_id):
    """Keep scripts and logs from separate looks runs distinct, even with several batches queued."""
    return f"XL-{shot['preset']}-{shot['lens']}-{shot['condition']}-{run_id[:12]}"


def is_ready(shot, wanted):
    record = folder(shot) / f"{shot['view']}__{shot['condition']}.json"
    picture = record.with_suffix(".png")
    if not record.is_file() or not picture.is_file():
        return False
    try:
        data = json.loads(record.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("frameSeal") != wanted or not isinstance(data.get("game"), dict):
            return False
        if "look" in shot:
            expected = {k: shot[k] for k in ("id", "key", "look", "view", "preset", "condition")}
            expected.update(file=picture.name, lookId=shot["look"]["id"],
                            exec=[] if shot["lens"] == "play" else [f"fov {LENSES['face']:g}"])
            if data.pop("recordSeal", None) != seal(data) or any(data.get(k) != v for k, v in expected.items()):
                return False
            game = data["game"]
            check_metadata(shot, raw_name(shot), game)
            raw = picture.read_bytes()
            return (game.get("pngSha1") == hashlib.sha1(raw).hexdigest()
                    and data.get("sha256") == hashlib.sha256(raw).hexdigest())
        check_resident(shot, data["game"])
        return data.get("sha256") == city_capture.digest(picture)
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        return False


def approach(near, far):
    """The two automatic views across a single switch. The shot list puts them next to each other."""
    return (PAIRED_VIEWS.get(near["view"]) == far["view"] and
            all(near[k] == far[k] for k in ("id", "preset", "condition")))


def same_session(first, second):
    """The hook clears weather history at start_session. A run and even a script can start several sessions."""
    def session(game):
        start = game["weatherHistory"][0]["frameId"]
        if (game["weatherHistoryTruncated"] is not False or not game["runId"] or not game["checkId"]
                or type(start) is not int or type(game["frameId"]) is not int or not 0 <= start <= game["frameId"]):
            return None
        return game["runId"], game["checkId"], start

    try:
        key = session(first)
        return key is not None and key == session(second) and first["frameId"] < second["frameId"]
    except (KeyError, IndexError, TypeError):
        return False


def reusable(shots, build, seals, cast):
    """Reuse distance pairs together. A restart between the two can change the room light at the same camera."""
    def ready(shot):
        return is_ready(shot, frame_seal(shot, build, seals, cast))

    with ThreadPoolExecutor(8) as pool:
        keep = list(pool.map(ready, shots))
    for index, (near, far) in enumerate(zip(shots, shots[1:])):
        if not approach(near, far):
            continue
        if keep[index] and keep[index + 1]:
            games = [json.loads((folder(s) / f"{s['view']}__{s['condition']}.json").read_text(encoding="utf-8"))["game"]
                     for s in (near, far)]
            if same_session(*games):
                continue
        keep[index] = keep[index + 1] = False
    return keep


def verified(cast):
    """The expected pictures whose bytes and seal hold for the present build. A picture from another game build is left
    out, because lids, eyes, heads and exposure are set in C++."""
    build, seals = build_inputs(), people_seals(cast)
    shots, _ = shot_list(cast, cameras(cast), city_capture.PRESETS, ("noon", "night"), GROUPS, rain=True)

    return {folder(s) / f"{s['view']}__{s['condition']}.png"
            for s, keep in zip(shots, reusable(shots, build, seals, cast)) if keep}


# ---- scripts for the playtest hook ---------------------------------------------------------------------------------

def steps_for(shots, spent):
    """One person after the other. `spent` counts the session's ticks, as in the city captures."""
    steps, setup, last, forced = [], None, None, -1
    for index, shot in enumerate(shots):
        hour, season, day, weather = city_capture.CONDITIONS[shot["condition"]]
        clock = {"op": "force_clock", "year": 1, "season": season, "day": day,
                 "tickInDay": round(hour * city_capture.TICKS_PER_HOUR), "speed": 1, "flag": False}
        sky = [clock, {"op": "force_weather", "speed": weather, "flag": True}]
        cost = city_capture.VIEW_TICKS + (weather == city_capture.RAIN) * city_capture.WET_TICKS
        # Reserve both positions before moving. There must be no trip to the title between them.
        pair = index + 1 < len(shots) and approach(shot, shots[index + 1])
        budget = 2 * cost + city_capture.FIRST_TICKS if pair else cost
        if spent[0] + budget > city_capture.SESSION_TICKS:
            steps += city_capture.renew_session()
            spent[0], setup, last = 0, None, None
            if "look" in shot:
                forced = None
        if setup != shot["condition"]:
            steps += sky
            setup, last = shot["condition"], None
        x, y, z, yaw, pitch = shot["pose"]
        blink, right, up = face(shot)
        level = LEVELS.get(shot["view"], -1)
        if level != forced:
            steps.append({"op": "resident_lod", "speed": level})
        if "look" in shot:
            # Apply even the 24 originals and repeat after any session restart.
            steps.append({"op": "resident_look", "lookId": shot["look"]["id"]})
        if "look" not in shot or last is None:
            steps.append({"op": "resident_face", "flag": True, "x": blink, "yaw": right, "pitch": up})
        here = (shot["id"], tuple(shot["pose"]))
        if last is None or last[0] != shot["id"]:
            frames = city_capture.FIRST_SETTLE_FRAMES if last is None else city_capture.SETTLE_FRAMES
            steps += [{"op": "set_camera_pose", "x": x, "y": y, "z": z, "yaw": yaw, "pitch": pitch},
                      *city_capture.settle_light(clock, frames)]
            spent[0] += cost + (last is None) * city_capture.FIRST_TICKS
        elif last != here:
            steps += [{"op": "set_camera_pose", "x": x, "y": y, "z": z, "yaw": yaw, "pitch": pitch},
                      {"op": "wait_ready"}, clock, {"op": "wait_frames", "frames": NEXT_FRAMES},
                      dict(clock), {"op": "wait_frames", "frames": 12}]
            spent[0] += NEXT_FRAMES + 40
            if "look" in shot and weather == city_capture.RAIN:
                spent[0] += city_capture.WET_TICKS
        else:
            frames = FACE_FRAMES if level == forced else LEVEL_FRAMES
            steps += [dict(clock), {"op": "wait_frames", "frames": frames}]
            spent[0] += frames + 12
        steps.append({"op": "capture_screenshot", "output": raw_name(shot), "residentId": shot["id"]})
        # Other actors can appear in the background. Leave them in their original clothes, including across scripts.
        if ("look" in shot and shot["look"]["id"] != shot["id"]
                and (index + 1 == len(shots) or shots[index + 1]["id"] != shot["id"])):
            steps.append({"op": "resident_look", "lookId": shot["id"]})
        last, forced = here, level
    return steps


def script(name, shots, preset):
    label, width, height = city_capture.PRESETS[preset]
    begin, *rest = city_capture.open_session()
    steps = [begin, {"op": "ui_set_graphics_preset", "target": label, **UPSCALE}, *rest, {"op": "resident_lod", "speed": -1}, *steps_for(shots, [0]),
             {"op": "resident_face", "flag": False}, {"op": "resident_lod", "speed": -1}, {"op": "quit_app"}]
    return {"schemaVersion": 1, "id": name, "kind": "Capture" if preset == "epic" else "Measure",
            "resolution": [width, height], "evidence": [raw_name(s) for s in shots], "steps": steps}


def stage(shot):
    group = next(name for name, views in GROUPS.items() if shot["view"] in views)
    return next(i for i, (preset, groups) in enumerate(STAGES) if preset == shot["preset"] and group in groups)


def launches(shots, people=PEOPLE_PER_LAUNCH):
    """[(preset, lens, shots)] in the order of STAGES. The lens is fixed when the game starts."""
    out = []
    for index, (preset, _) in enumerate(STAGES):
        for lens in ("face", "play"):
            mine = [s for s in shots if stage(s) == index and s["lens"] == lens]
            ids = list(dict.fromkeys(s["id"] for s in mine))
            for start in range(0, len(ids), people):
                some = set(ids[start:start + people])
                out.append((preset, lens, [s for s in mine if s["id"] in some]))
    return out


def split(shots, preset, label):
    """Scripts of a few people, smaller where the loader's 64 KiB would not hold them."""
    ids = list(dict.fromkeys(s["id"] for s in shots))
    pending = [[s for s in shots if s["id"] in ids[i:i + PEOPLE_PER_SCRIPT]] for i in range(0, len(ids), PEOPLE_PER_SCRIPT)]
    done = []
    while pending:
        some = pending.pop(0)
        # One condition after the other: a change of hour costs a long settle.
        some = sorted(some, key=lambda s: list(city_capture.CONDITIONS).index(s["condition"]))
        data = script(f"{label}-{len(done)}", some, preset)
        if (len(city_capture.script_text(data)) > city_capture.MAX_SCRIPT_BYTES
                or ("look" in some[0] and len(data["steps"]) > LOOK_STEPS_PER_SCRIPT)):
            middle = len(some) // 2
            if middle and approach(some[middle - 1], some[middle]):
                middle += -1 if middle > 1 else 1
            if not 0 < middle < len(some):
                raise ValueError("the loader cannot fit one view or one distance pair")
            pending[:0] = [some[:middle], some[middle:]]
        else:
            done.append((data, some))
    return done


# ---- the run -------------------------------------------------------------------------------------------------------

def check_metadata(shot, filename, game, script_id=None, run_id=None):
    if not isinstance(game, dict):
        raise ValueError("invalid viewport metadata")
    label, width, height = city_capture.PRESETS[shot["preset"]]
    hour, season, day, weather = city_capture.CONDITIONS[shot["condition"]]
    wanted = {"filename": filename, "effectivePreset": label,
              "observedBackbufferWidth": width, "observedBackbufferHeight": height, "screenPercentageActual": 100,
              "lensBlocked": False}
    if script_id is not None:
        wanted.update(checkId=script_id, runId=run_id)
    for key, value in wanted.items():
        if game.get(key) != value:
            raise ValueError(f"{key} is {game.get(key)!r}, expected {value!r}")
    pose = game["cameraPose"]
    for key, value in zip(("eyeXCm", "eyeYCm", "eyeZCm", "pitchDeg"), (*shot["pose"][:3], shot["pose"][4])):
        if not math.isclose(pose[key], value, abs_tol=.02, rel_tol=0):
            raise ValueError(f"camera {key} is {pose[key]}, expected {value}")
    if not math.isclose(math.remainder(pose["yawDeg"] - shot["pose"][3], 360), 0, abs_tol=.02):
        raise ValueError("camera yaw differs")
    if not math.isclose(pose["fovDeg"], LENSES[shot["lens"]], abs_tol=.05):
        raise ValueError(f"the lens is {pose['fovDeg']} degrees, expected {LENSES[shot['lens']]}")
    check_resident(shot, game)
    ticks = game["clock"]["tickInDay"] - round(hour * city_capture.TICKS_PER_HOUR)
    date = tuple(game["clock"][k] for k in ("year", "season", "day"))
    if not 0 <= ticks <= 2 * city_capture.CLOCK_TOLERANCE_TICKS or date != (1, season, day):
        raise ValueError(f"the clock is {ticks} ticks off on {date}, expected {(1, season, day)}")
    state = {city_capture.CLEAR: "Clear", city_capture.RAIN: "Rain"}[weather]
    if game["weather"]["state"] != state or game["weather"]["blendAlpha"] != 1:
        raise ValueError(f"the weather is {game['weather']['state']}")
    if "look" in shot:
        if type(game.get("frameId")) is not int or game["frameId"] < 0 or game.get("packaged") is not False:
            raise ValueError("no editor frame id")
        run = game.get("runId", "")
        if (not city_capture.RUN_ID_RE.fullmatch(run)
                or not re.fullmatch(look_label(shot, run) + r"-[0-9]+", game.get("checkId", ""))):
            raise ValueError("wrong run or script")
        if game.get("seed") != "20260101" or game["overrides"]["forcedWeather"] is not True:
            raise ValueError("uncontrolled seed or weather")
        if weather == city_capture.RAIN and game["overrides"]["precipitationSettled"] is not True:
            raise ValueError("rain has not settled")


def check(shot, picture, game, script_id, run_id):
    """Refuse a picture that is not what the shot list asked for."""
    from PIL import Image, ImageStat

    check_metadata(shot, picture.name, game, script_id, run_id)
    if "look" in shot:
        with picture.open("rb") as stream:
            if game.get("pngSha1") != hashlib.file_digest(stream, "sha1").hexdigest():
                raise ValueError("PNG does not match the viewport frame")
    _, width, height = city_capture.PRESETS[shot["preset"]]
    with Image.open(picture) as image:
        if image.size != (width, height) or ImageStat.Stat(image.convert("L")).mean[0] < .3:
            raise ValueError("wrong size or a black picture")


def face_grey(picture):
    """Mean brightness of the middle of the face in a portrait, 0 to 255. The survey knows lamps but no daylight, and at
    noon the lamps are off, so only the picture tells whether a room is too dark."""
    from PIL import Image, ImageStat
    with Image.open(picture) as image:
        w, h = image.size
        return round(ImageStat.Stat(image.convert("L").crop((int(w * .46), int(h * .38), int(w * .54), int(h * .62)))).mean[0], 1)


def head_px(shot):
    width = city_capture.PRESETS[shot["preset"]][1]
    return round(HEAD_CM / shot["farCm"] * width / 2 / math.tan(math.radians(LENSES[shot["lens"]] / 2)))


def textures_built(log):
    """How many of the people's textures the editor still built after the hook had called the city ready for the first
    time. Until its texture is there a person shows black skin. What is built before that, the hook waits for."""
    before, mark, late = log.partition("Crossings ready:")
    if not mark:
        late = before
    return sum("Building texture" in line and "/Characters/Residents/" in line for line in late.splitlines())


def interrupted_scripts(log):
    """Script indices overlapping a local derived-data outage, even if the viewport reported zero wanting textures.

    launch_fault already checked one PASS per script. Log frame numbers wrap every thousand frames.
    """
    affected = set()
    offline = False
    for index, section in enumerate(log.split("Playtest script finished: PASS")[:-1]):
        if offline:
            affected.add(index)
        for line in section.splitlines():
            if "LogZenServiceInstance:" not in line:
                continue
            if "Local ZenServer is unreachable" in line or "Unable to reach Local Unreal Zen Storage Server" in line:
                offline = True
                affected.add(index)
            elif "post recovery finished" in line:
                offline = "status: Healthy" not in line
                affected.add(index)
    return affected


def launch_fault(code, log, scripts, people):
    """Why nothing from a launch may be kept, or an empty string. The launcher is content with a single PASS, and the hook
    goes on after a failed step and still takes the picture."""
    passed, failed = (log.count(f"Playtest script finished: {word}") for word in ("PASS", "FAIL"))
    if failed or passed != scripts:
        return f"{passed} of {scripts} scripts passed and {failed} failed"
    if mark := next((m for m in ERROR_MARKS if m in log), None):
        return f"the log says {mark!r}"
    if code:
        return f"the launcher ended with {code}"
    if f"Load map complete {city_capture.MAP}" not in log:
        return "the city was not loaded"
    standing = [int(n) for n in re.findall(r"LogMurimGame: (\d+) residents stand in the city", log)]
    if not standing or set(standing) != {people} or "Residents without assets are left out" in log:
        return f"{sorted(set(standing)) or 'no'} residents stood in the city, expected {people}"
    return ""


def run(preset, lens, shots, build, seals, cast, commands=(), again=True, *, read_build=None):
    """One start of the game. Returns the number of pictures that passed."""
    label, width, height = city_capture.PRESETS[preset]
    looks = "look" in shots[0]
    run_id = uuid.uuid4().hex
    name = look_label(shots[0], run_id) if looks else f"XR-{preset}-{lens}"
    log_name = f"{name}.log" if looks else f"residents-{preset}-{lens}.log"
    parts = split(shots, preset, name)
    paths, ids = [], {}
    for index, (data, some) in enumerate(parts):
        path = SCRIPTS / f"{name}-{index}.json"
        city_capture.write(path, data)
        paths.append(path.relative_to(ROOT).as_posix())
        ids.update({raw_name(s): data["id"] for s in some})
    for shot in shots:
        raw = city_capture.HOOK_OUT / raw_name(shot)
        raw.unlink(missing_ok=True)
        raw.with_suffix(".meta.json").unlink(missing_ok=True)
    source = f"-PlaytestScript={paths[0]}"
    if len(paths) > 1:
        batch = SCRIPTS / f"{name}-batch.json"
        city_capture.write(batch, {"schemaVersion": 1, "scripts": paths})
        source = f"-PlaytestBatch={batch.relative_to(ROOT).as_posix()}"
    commands = [*([] if lens == "play" else [f"fov {LENSES[lens]:g}"]), *commands]
    extra = [f"-ExecCmds={','.join(commands)}"] if commands else []
    print(f"{preset} {lens}: {len(shots)} pictures of {sorted({s['id'] for s in shots})}", flush=True)
    code = city_capture.launch(
        [city_capture.MAP, "-game", source, "-ForceSeed=20260101", "-MurimNoLane",
         f"-MurimPlaytestIni=Saved/Playtest/residents_{preset}.ini", "-RenderOffscreen", "-MurimNoCursorWarp",
         "-Windowed", f"-ResX={width}", f"-ResY={height}", "-ForceRes", "-nosound", "-nosplash", "-unattended",
         "-usefixedtimestep", "-fps=30", "-Deterministic", "-devlog", "-stdout", "-FullStdOutLogOutput",
         f"-PlaytestRunId={run_id}", *extra], log_name, {}, success="Playtest script finished: PASS")
    if cast != on_disk():
        print("Residents.json changed since it was read, so nothing is kept. Run the same command again.")
        return 0
    if not same_build(build, (read_build or build_inputs)()) or seals != people_seals(cast):
        print("The build changed during the run, so nothing is kept. Run the same command again.")
        return 0
    path = LOGS / log_name
    if not path.is_file():
        print(f"No editor log for {name}, so nothing is kept. Check the launch and build receipt.")
        return 0
    log = path.read_text(encoding="utf-8", errors="replace")
    if fault := launch_fault(code, log, len(parts), len(cast)):
        print(f"Nothing of this launch is kept: {fault}")
        return 0
    if built := textures_built(log):
        print(f"{built} textures of the people were still being built, so these pictures show black skin and are dropped")
        return run(preset, lens, shots, build, seals, cast, commands[bool(lens != "play"):],
                   again=False, read_build=read_build) if again else 0
    if looks and (affected := interrupted_scripts(log)):
        # Keep complete, unaffected scripts. Retry the rest in a fresh editor with its own run and frame bindings.
        clean = [part for i, part in enumerate(parts) if i not in affected]
        retry = [shot for i, (_, some) in enumerate(parts) if i in affected for shot in some]
        print(f"{name}: local Zen service interrupted scripts {sorted(affected)}, dropping {len(retry)} frames")
        passed = collect(clean, build, seals, cast, commands, ids, run_id) if clean else 0
        if again:
            passed += run(preset, lens, retry, build, seals, cast, commands[bool(lens != "play"):],
                          again=False, read_build=read_build)
        return passed
    return collect(parts, build, seals, cast, commands, ids, run_id)


def collect(parts, build, seals, cast, commands, ids, run_id):
    """Only save validated pairs of game metadata and PNG, in actual capture order."""
    shots = [s for _, part in parts for s in part]
    looks = "look" in shots[0]
    passed = 0
    last_frame = -1
    for shot in shots:
        raw = city_capture.HOOK_OUT / raw_name(shot)
        meta = raw.with_suffix(".meta.json")
        try:
            game = json.loads(meta.read_text(encoding="utf-8-sig"))
            check(shot, raw, game, ids[raw.name], run_id)
            if looks:
                if game["frameId"] <= last_frame:
                    raise ValueError("viewport frames out of order")
                last_frame = game["frameId"]
        except (OSError, ValueError, KeyError, TypeError) as error:
            print(f"{raw.name}: {error}")
            continue
        target = folder(shot)
        target.mkdir(parents=True, exist_ok=True)
        picture = raw.replace(target / f"{shot['view']}__{shot['condition']}.png")
        record = {"file": picture.name, "sha256": city_capture.digest(picture), "id": shot["id"], "key": shot["key"],
                  "view": shot["view"], "condition": shot["condition"], "preset": shot["preset"],
                  "lensDeg": game["cameraPose"]["fovDeg"], "farCm": shot["farCm"], "sideDeg": shot["sideDeg"],
                  "headPx": head_px(shot), "faceGrey": face_grey(picture) if shot["view"] == "portrait" else None,
                  "face": face(shot), "forcedLevel": LEVELS.get(shot["view"]),  # requests. game.resident is the read-back
                  "feetCm": shot["row"]["feetCm"], "yawDeg": shot["row"]["yawDeg"],
                  "frameSeal": frame_seal(shot, build, seals, cast), "build": build,
                  "personSha256": seals[shot["id"]], "exec": commands, "game": game}
        if looks:
            record.update(look=shot["look"], lookId=shot["look"]["id"])
            record["recordSeal"] = seal(record)
        if record["faceGrey"] is not None and record["faceGrey"] < DARK_FACE:
            print(f"{shot['id']:02d} {shot['key']} is too dark to judge at {shot['condition']}: face {record['faceGrey']}")
        picture.with_suffix(".json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8", newline="\n")
        meta.unlink(missing_ok=True)
        passed += 1
    print(f"{passed} of {len(shots)} pictures passed", flush=True)
    return passed


# ---- sheets --------------------------------------------------------------------------------------------------------

def tile(picture, size, text, good, crop=None):
    from PIL import Image, ImageDraw
    if picture in good:
        image = Image.open(picture).convert("RGB")
        if crop:  # share of width and height round the middle
            w, h = image.size
            image = image.crop((round(w * (1 - crop[0]) / 2), round(h * (1 - crop[1]) / 2),
                                round(w * (1 + crop[0]) / 2), round(h * (1 + crop[1]) / 2)))
        image.thumbnail(size, Image.LANCZOS)
    else:
        image = Image.new("RGB", size, (60, 20, 20))
        text += " missing"
    out = Image.new("RGB", size, (12, 12, 12))
    out.paste(image, ((size[0] - image.width) // 2, 0))
    ImageDraw.Draw(out).text((6, 4), text, fill=(255, 240, 120))
    return out


def board(rows, target):
    """Rows of finished tiles, written as one JPEG."""
    from PIL import Image
    width = max(sum(t.width for t in row) for row in rows)
    out = Image.new("RGB", (width, sum(max(t.height for t in row) for row in rows)))
    y = 0
    for row in rows:
        x = 0
        for one in row:
            out.paste(one, (x, y))
            x += one.width
        y += max(t.height for t in row)
    target.parent.mkdir(parents=True, exist_ok=True)
    out.save(target, quality=90)


CROPS = {"portrait": (.62, 1.), "figure": (.4, .62), "back": (.5, .85), "shoulder": (.6, 1.)}


def sheets(rows):
    """A sheet per person, a sheet per district and condition, and manifest.json with every SHA-256. Only pictures whose
    seal and bytes hold are used, the rest shows as missing. False if `rows` is no longer what Residents.json says."""
    if rows != on_disk():
        print("Residents.json changed since it was read, so no sheet is written. Run the same command again.")
        return False
    good, made = verified(rows), 0
    where = {r["id"]: f"{r['id']:02d}_{r['key']}" for r in rows}
    for preset in city_capture.PRESETS:
        base = OUT / preset
        for row in rows:
            mine = base / where[row["id"]]
            sheet = OUT / "sheets" / f"{where[row['id']]}_{preset}.jpg"
            if not any(p.parent == mine for p in good):
                sheet.unlink(missing_ok=True)
                continue
            lines = [[tile(mine / f"{view}__{condition}.png", (480, 480), f"{where[row['id']]} {view} {condition} {preset}",
                           good, CROPS[view]) for view in CROPS] for condition in ("noon", "night")]
            lines.append([tile(mine / f"eyes-{k}__noon.png", (274, 200), k, good, (.34, .42)) for k in EYES])
            lines.append([tile(mine / f"{v}__noon.png", (384, 300), f"{int(v[3:]) / 100:.1f} m", good,
                               (min(1., 260 / int(v[3:])), min(1., 390 / int(v[3:])))) for v in distances(row["id"])])
            lines.append([tile(mine / f"{view}__noon.png", (640, 640), f"forced {view}", good, (.3, .6)) for view in LEVELS])
            board(lines, sheet)
            made += 1
        for district in sorted({r["district"] for r in rows}):
            for condition in ("noon", "night", "rainnoon"):
                group = [r for r in rows if r["district"] == district]
                views = RAIN_VIEWS if condition == "rainnoon" else tuple(CROPS)
                files = [base / where[r["id"]] / f"{v}__{condition}.png" for r in group for v in views]
                sheet = OUT / "sheets" / f"{district}_{condition}_{preset}.jpg"
                if any(f in good for f in files):
                    board([[tile(base / where[r["id"]] / f"{v}__{condition}.png", (480, 480), f"{where[r['id']]} {v}",
                                 good, CROPS[v]) for r in group] for v in views], sheet)
                    made += 1
                else:
                    sheet.unlink(missing_ok=True)
    entries = []
    for picture in sorted(good):
        data = json.loads(picture.with_suffix(".json").read_text(encoding="utf-8"))
        entries.append({k: data.get(k) for k in ("id", "key", "view", "condition", "preset", "lensDeg", "headPx", "faceGrey",
                                                 "forcedLevel", "sha256", "frameSeal")}
                       | {"file": picture.relative_to(OUT).as_posix(), "commit": data["build"]["commit"],
                          "resident": data["game"]["resident"]})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "manifest.json").write_text(json.dumps({"schemaVersion": 2, "pictures": entries}, indent=1) + "\n",
                                       encoding="utf-8", newline="\n")
    left = len(list(OUT.glob("*/*/*.png"))) - len(entries)
    print(f"{made} sheets and {len(entries)} verified pictures in {OUT.relative_to(ROOT)}, {left} left out as stale")
    return True


def names(text, known, parser, what):
    out = [n for n in text.split(",") if n]
    wrong = [n for n in out if n not in known]
    if wrong or not out:
        parser.error(f"unknown {what} {wrong}. Known: {', '.join(known)}")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ids", default="", help="numbers of the people, all without it")
    parser.add_argument("--presets", default="epic,low")
    parser.add_argument("--conditions", default="noon,night")
    parser.add_argument("--views", default=",".join(GROUPS))
    parser.add_argument("--rain", action="store_true", help="also portrait and figure in the rain at noon on Epic")
    parser.add_argument("--per-launch", type=int, default=PEOPLE_PER_LAUNCH, help="people in one start of the game")
    parser.add_argument("--trial", action="store_true", help="faces without shapes, kept apart, never evidence")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--sheets", action="store_true")
    args = parser.parse_args()
    global OUT, TRIAL
    TRIAL = args.trial
    if TRIAL:
        OUT = OUT.with_name("captures-trial")
    commands = ["r.MorphTarget.Enable 0"] if args.trial else []
    cast = rows = on_disk()
    if args.sheets:
        return 0 if sheets(rows) else 1
    wanted = names(args.ids, [str(r["id"]) for r in rows], parser, "ids") if args.ids else []
    rows = [r for r in rows if not wanted or str(r["id"]) in wanted]
    found = cameras(rows)
    shots, missing = shot_list(rows, found, names(args.presets, city_capture.PRESETS, parser, "presets"),
                               names(args.conditions, ("noon", "night", "rainnoon"), parser, "conditions"),
                               names(args.views, GROUPS, parser, "views"), args.rain)
    for number, view, why in missing:
        print(f"{number:02d} {view}: no clear camera, {why}")
    lacking = sorted({(number, view) for number, view, _ in missing if not view.startswith(MAY_LACK)})
    seals = people_seals(cast)
    absent = sorted(i for i, s in seals.items() if s is None)
    if absent:
        print(f"not imported yet: {absent}")
    shots = [s for s in shots if seals[s["id"]]]
    if args.dry_run:
        for preset, lens, some in launches(shots, args.per_launch):
            print(f"{preset} {lens}: {len(some)} pictures, {len(split(some, preset, 'dry'))} scripts, "
                  f"{sorted({s['id'] for s in some})}, head {min(map(head_px, some))} to {max(map(head_px, some))} px")
        return 1 if lacking else 0
    if fault := city_capture.compiled.stale(ROOT):
        print(f"refusing to start: {fault}")
        return 1
    build = build_inputs()
    todo = [s for s, keep in zip(shots, reusable(shots, build, seals, cast)) if not keep]
    print(f"{len(shots) - len(todo)} of {len(shots)} pictures are ready", flush=True)
    failed = 0
    for preset, lens, some in launches(todo, args.per_launch):
        passed = run(preset, lens, some, build, seals, cast, commands)
        failed += len(some) - passed
        if not passed:
            print("Stopped, because a whole launch gave nothing. Finished pictures are kept.")
            break
    failed += not sheets(cast)
    if lacking:
        print(f"INCOMPLETE, these views have no camera: {lacking}")
    return 1 if failed or absent or lacking else 0


if __name__ == "__main__":
    raise SystemExit(main())
