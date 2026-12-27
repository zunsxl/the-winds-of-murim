"""Bring Hua Yan's clips into the game project against SKEL_HuaYan, then reopen them and compare with Blender.

  python tools/ue_import/import_hero_animations.py            import, then verify in a second editor session
  python tools/ue_import/import_hero_animations.py verify     check the saved assets only
  python tools/ue_import/import_hero_animations.py import,verify Jog,Land     import only these clips, then verify all of them

Reads Staging/Characters/HuaYan/Animations/*.fbx, joints.json beside them and Content/Data/HeroAnimation.json. The mesh and
skeleton must already be imported by import_hero_character.py. Runs Unreal through tools/shuangjin/common/dcc.py. The same
file runs inside the editor. `verify` writes unreal.json beside the clips.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STAGE = ROOT / "Staging/Characters/HuaYan/Animations"
FACTS = ROOT / "Content/Data/HeroAnimation.json"
JOINTS = STAGE / "joints.json"
REPORT = STAGE / "unreal.json"
CONTENT = ROOT / "Content/Characters/HuaYan/Animations"
ASIDE = ROOT / "Saved/HeroTeam/animation/replaced_clips"
FOLDER = "/Game/Characters/HuaYan/Animations"
SKELETON = "/Game/Characters/HuaYan/SKEL_HuaYan"
MESH = "/Game/Characters/HuaYan/SK_HuaYan"
STEPS = ("import", "verify")
FPS = 60
LIMIT_CM = .1
LIMIT_DEG = .5
LEAST_KEYS = 5     # per clip, and every joint at each of them
JOINT_COUNT = 89
BAD = ("LogPython: Error:", "Fatal error:", "Traceback (most recent call last)", "LogFbx: Error", "LogFbx: Warning")


def load_facts(path: Path = FACTS) -> list[dict]:
    """Clip facts with the checks the animation instance relies on."""
    data = json.loads(path.read_text(encoding="utf8"))
    if data["schemaVersion"] != 1:
        raise ValueError("Unknown clip facts version")
    seen = set()
    for clip in data["clips"]:
        name, seconds = clip["name"], clip["durationSec"]
        if name in seen or clip["asset"] != f"A_HuaYan_{name}":
            raise ValueError(f"Bad or repeated clip name {name}")
        seen.add(name)
        if seconds <= 0 or abs(seconds * FPS - round(seconds * FPS)) > .01:
            raise ValueError(f"{name} does not end on a frame")
        for side in ("left", "right"):
            last = 0.
            for start, end in clip[side]:
                if not last <= start < end <= 1.:
                    raise ValueError(f"{name} has a broken {side} window")
                last = end
        if clip["loop"] and clip["strideCm"] and abs(clip["speedCmPerSec"] * seconds / clip["strideCm"] - 1.) > .005:
            raise ValueError(f"{name} speed, stride and length disagree")
    return data["clips"]


def times(a, b):
    """Product of two quaternions given as x, y, z, w. The second turn happens first."""
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def turn_error(pose, rest, wanted) -> float:
    """Degrees between the turn a joint makes from its rest pose in Unreal and the same turn in Blender.

    Only the turn away from rest is compared, in component space. The way each program points the axes of a joint cancels out as long
    as clip and mesh agree. If they disagree the skin tears although every joint is in the right place, and this shows it.
    """
    size = sum(k * k for k in rest)
    back = (-rest[0] / size, -rest[1] / size, -rest[2] / size, rest[3] / size)
    gap = times(times(pose, back), (-wanted[0], -wanted[1], -wanted[2], wanted[3]))
    return math.degrees(2. * math.atan2(math.hypot(*gap[:3]), abs(gap[3])))


def load_wanted(path: Path, clips: list[dict]) -> dict:
    """Blender's joints, refused unless every joint and enough keys of every clip are there."""
    wanted = json.loads(path.read_text(encoding="utf8"))["clips"]
    for row in clips:
        keys = wanted[row["name"]]
        if len(keys) < LEAST_KEYS or any(len(joints) != JOINT_COUNT for joints in keys.values()):
            raise ValueError(f"{row['name']} has too few keys or joints to compare")
        if any(len(value) != 7 for joints in keys.values() for value in joints.values()):
            raise ValueError(f"{row['name']} has no joint rotations to compare")
    return wanted


def plan(argument: str) -> list[list[str]]:
    """Editor sessions to run. Verification gets a fresh editor, so it reads what was saved."""
    steps = argument.split(",") if argument else list(STEPS)
    unknown = [s for s in steps if s not in STEPS]
    if unknown:
        raise SystemExit(f"Unknown step {unknown}. Choose from {', '.join(STEPS)}")
    return [[s] for s in STEPS if s in steps]


def chosen(clips: list[dict], names: str = "") -> list[dict]:
    """The clips named in a comma-separated list, or all of them."""
    wanted = [n for n in names.split(",") if n]
    if unknown := set(wanted) - {c["name"] for c in clips}:
        raise SystemExit(f"Unknown clips {sorted(unknown)}")
    return [c for c in clips if not wanted or c["name"] in wanted]


def missing(clips: list[dict], folder: Path = STAGE) -> list[str]:
    return [c["asset"] for c in clips if not (folder / f"{c['asset']}.fbx").is_file()]


def launch(steps: list[str], only: str = "") -> bool:
    log = ROOT / "Saved/HeroTeam/animation/logs" / f"ue-{'-'.join(steps)}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(ROOT / "tools/shuangjin/common/dcc.py"), "ue", "/Engine/Maps/Templates/Template_Default",
           f"-ExecutePythonScript={Path(__file__).as_posix()}", "-unattended", "-nop4", "-nosplash", "-nosound", "-stdout",
           "-FullStdOutLogOutput", "-RenderOffscreen"]
    env = {**os.environ, "HERO_CLIP_STEPS": ",".join(steps), "HERO_CLIP_ONLY": only, "PYTHONDONTWRITEBYTECODE": "1"}
    bad, done = [], False
    with log.open("w", encoding="utf8", errors="replace") as out, subprocess.Popen(
            cmd, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf8", errors="replace") as run:
        for line in run.stdout:
            out.write(line)
            done |= "[CLIPS] COMPLETE" in line
            if any(mark in line for mark in BAD):
                bad.append(line.rstrip()[:400])
            if "[CLIPS]" in line or line.startswith("[dcc]"):
                print(line.rstrip()[:300], flush=True)
        run.wait()
    sys.path.insert(0, str(ROOT))
    from tools.shuangjin.engine.run import strip_editor_litter
    strip_editor_litter()
    for line in bad[:12]:
        print(line)
    good = done and not bad
    print("[CLIPS]", "OK" if good else "FAILED", "+".join(steps), log.relative_to(ROOT).as_posix(), flush=True)
    return good


def wait_until_free(files: list[Path], limit_sec: float = 1800., pause_sec: float = 5.) -> None:
    """A game run from a linked build folder reads these very files. Let it finish instead of failing half way."""
    end, told = time.monotonic() + limit_sec, False
    while True:
        try:
            for file in files:
                with file.open("r+b"):
                    pass
            return
        except PermissionError:
            if time.monotonic() > end:
                raise SystemExit("Another program still uses the clips. Nothing was changed") from None
            if not told:
                print("[CLIPS] another program uses the clips, waiting", flush=True)
                told = True
            time.sleep(pause_sec)


def replace_clips(clips: list[dict], run, folder: Path = CONTENT, aside: Path = ASIDE) -> bool:
    """Import into an empty folder, and bring the old clips back if anything goes wrong.

    Importing over a saved clip keeps the settings stored in it.
    """
    names = [f"{c['asset']}.uasset" for c in clips]
    if aside.exists() and any(aside.iterdir()):
        raise SystemExit(f"{aside} still holds clips from an interrupted import. Put them back or delete them first")
    aside.mkdir(parents=True, exist_ok=True)
    wait_until_free([folder / name for name in names if (folder / name).is_file()])
    moved, good = [], False
    try:
        for name in names:
            if (folder / name).is_file():
                os.replace(folder / name, aside / name)  # one step on the same drive, never a half copy
                moved.append(name)
        good = run(["import"]) and all((folder / name).is_file() for name in names)
    finally:
        for name in moved:
            if good:
                (aside / name).unlink()
            else:
                (folder / name).unlink(missing_ok=True)
                os.replace(aside / name, folder / name)
    return good


def main(argument: str = "", only: str = "") -> int:
    clips = load_facts()
    fresh = chosen(clips, only)
    sessions = plan(argument)
    if absent := missing(clips):
        raise SystemExit(f"Run tools/dcc/hero/animation first. Missing {absent}")
    for steps in sessions:
        if not (replace_clips(fresh, lambda s: launch(s, only)) if steps == ["import"] else launch(steps)):
            return 1
    return 0


# Everything below runs inside Unreal.

def say(text: str) -> None:
    ue.log("[CLIPS] " + text)


def import_clip(asset: str, skeleton):
    ui = ue.FbxImportUI()
    for key, value in dict(automated_import_should_detect_type=False, import_mesh=False, import_as_skeletal=True, import_animations=True,
                           mesh_type_to_import=ue.FBXImportType.FBXIT_ANIMATION, import_textures=False, import_materials=False,
                           create_physics_asset=False, skeleton=skeleton).items():
        ui.set_editor_property(key, value)
    # The same switches as the mesh. Force Front XAxis also turns the axes of every joint, so without it all joints land in the right
    # place and still tear the skin. For a clip without a mesh it leaves the root 90 degrees round, hence the rotation as well.
    for key, value in dict(convert_scene=True, convert_scene_unit=True, force_front_x_axis=True,
                           import_rotation=ue.Rotator(roll=0., pitch=0., yaw=-90.), import_uniform_scale=1.,
                           animation_length=ue.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME, import_bone_tracks=True,
                           use_default_sample_rate=False, custom_sample_rate=FPS, remove_redundant_keys=False).items():
        ui.anim_sequence_import_data.set_editor_property(key, value)
    task = ue.AssetImportTask()
    for key, value in dict(filename=str(STAGE / f"{asset}.fbx"), destination_path=FOLDER, destination_name=asset, automated=True,
                           replace_existing=True, replace_existing_settings=True, save=False, options=ui, factory=ue.FbxFactory()).items():
        task.set_editor_property(key, value)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    clip, = [obj for obj in task.get_objects() if isinstance(obj, ue.AnimSequence)]
    return clip


def step_import(clips: list[dict]) -> None:
    ue.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    skeleton = ue.EditorAssetLibrary.load_asset(SKELETON)
    if not isinstance(skeleton, ue.Skeleton):
        raise RuntimeError("Missing " + SKELETON + ". Run import_hero_character.py first")
    for row in clips:
        if ue.EditorAssetLibrary.does_asset_exist(f"{FOLDER}/{row['asset']}"):
            raise RuntimeError(row["asset"] + " should have been moved aside first")
        clip = import_clip(row["asset"], skeleton)
        clip.set_editor_property("enable_root_motion", False)
        if not ue.EditorAssetLibrary.save_loaded_asset(clip, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + row["asset"])
        say(f"imported {row['asset']} {ue.AnimationLibrary.get_num_keys(clip)} keys")


def mesh_rest(mesh, names) -> dict:
    """Rest pose of the mesh that wears the clips, in component space, read from a component that plays nothing."""
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    actor = actors.spawn_actor_from_class(ue.SkeletalMeshActor, ue.Vector(), ue.Rotator(), transient=True)
    component = actor.skeletal_mesh_component
    component.set_skeletal_mesh_asset(mesh)
    out = {n: component.get_socket_transform(n, ue.RelativeTransformSpace.RTS_COMPONENT) for n in names}
    actors.destroy_actor(actor)
    return {n: (p.rotation.x, p.rotation.y, p.rotation.z, p.rotation.w) for n, p in out.items()}


def compare(clip, wanted: dict, rest: dict, kind) -> dict:
    """Largest distance and largest turn between a joint in Unreal and the same joint in Blender."""
    options = ue.AnimPoseEvaluationOptions()
    options.set_editor_property("evaluation_type", kind)
    row = {"cm": 0., "cm_at": "", "deg": 0., "deg_at": ""}
    for frame, joints in wanted.items():
        pose = ue.AnimPoseExtensions.get_anim_pose_at_time(clip, int(frame) / FPS, options)
        for name, (x, y, z, *turn) in joints.items():
            joint = ue.AnimPoseExtensions.get_bone_pose(pose, name, ue.AnimPoseSpaces.WORLD)
            at, q = joint.translation, joint.rotation
            away = math.dist((at.x, at.y, at.z), (x, y, z))
            turned = turn_error((q.x, q.y, q.z, q.w), rest[name], turn)
            if away > row["cm"]:
                row["cm"], row["cm_at"] = away, f"{name} at key {frame}"
            if turned > row["deg"]:
                row["deg"], row["deg_at"] = turned, f"{name} at key {frame}"
    return {k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()}


def step_verify(clips: list[dict]) -> None:
    wanted = load_wanted(JOINTS, clips)
    mesh = ue.EditorAssetLibrary.load_asset(MESH)
    if not isinstance(mesh, ue.SkeletalMesh) or mesh.skeleton.get_path_name() != f"{SKELETON}.SKEL_HuaYan":
        raise RuntimeError("Missing the mesh, or it wears another skeleton")
    names = list(next(iter(next(iter(wanted.values())).values())))
    rest = mesh_rest(mesh, names)
    # The clips play on the skeleton and the skin hangs on the mesh. Both have to rest alike.
    own = mesh.skeleton.get_reference_pose()
    for name in names:
        q = ue.AnimPoseExtensions.get_bone_pose(own, name, ue.AnimPoseSpaces.WORLD).rotation
        if turn_error((q.x, q.y, q.z, q.w), rest[name], (0., 0., 0., 1.)) > .01:
            raise RuntimeError(f"Mesh and skeleton rest differently at {name}")
    rows, faults = [], []
    for row in clips:
        asset, target = row["asset"], wanted[row["name"]]
        clip = ue.EditorAssetLibrary.load_asset(f"{FOLDER}/{asset}")
        if not isinstance(clip, ue.AnimSequence):
            raise RuntimeError("Missing " + asset)
        if clip.get_editor_property("skeleton").get_path_name() != f"{SKELETON}.SKEL_HuaYan":
            raise RuntimeError(asset + " uses another skeleton")
        keys = ue.AnimationLibrary.get_num_keys(clip)
        seconds = ue.AnimationLibrary.get_sequence_length(clip)
        raw = compare(clip, target, rest, ue.AnimDataEvalType.RAW)
        packed = compare(clip, target, rest, ue.AnimDataEvalType.COMPRESSED)
        rows.append({"asset": asset, "keys": keys, "seconds": round(seconds, 4), "sampled_keys": len(target), "joints": len(names),
                     "raw": raw, "compressed": packed})
        if (keys != round(row["durationSec"] * FPS) + 1 or abs(seconds - row["durationSec"]) > .001
                or max(raw["cm"], packed["cm"]) > LIMIT_CM or max(raw["deg"], packed["deg"]) > LIMIT_DEG):
            faults.append(asset)
        say(f"{asset} {keys} keys {seconds:.3f} s | raw {raw['cm']:.4f} cm {raw['deg']:.3f} deg | compressed {packed['cm']:.4f} cm "
            f"{packed['deg']:.3f} deg ({packed['deg_at']}){' FAULT' if asset in faults else ''}")
    REPORT.write_text(json.dumps({"engine": ue.SystemLibrary.get_engine_version(), "limit_cm": LIMIT_CM, "limit_deg": LIMIT_DEG,
                                  "compared": "component space, turn away from the rest pose of the mesh", "faults": faults,
                                  "clips": rows}, indent=1) + "\n", encoding="utf8", newline="\n")
    if faults:
        raise RuntimeError(f"{len(faults)} of {len(clips)} clips differ from Blender: {faults}")


def inside() -> None:
    try:
        clips = load_facts()
        for step in os.environ["HERO_CLIP_STEPS"].split(","):
            if step == "import":
                step_import(chosen(clips, os.environ.get("HERO_CLIP_ONLY", "")))
            else:
                step_verify(clips)
        say("COMPLETE")
    except Exception:
        ue.log_error("[CLIPS] " + traceback.format_exc())
    finally:
        ue.SystemLibrary.quit_editor()


try:
    import unreal as ue
except ImportError:
    ue = None

if ue is not None and "HERO_CLIP_STEPS" in os.environ:
    inside()
elif __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:3]))
