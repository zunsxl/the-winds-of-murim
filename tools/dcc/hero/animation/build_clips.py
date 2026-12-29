"""Build every Hua Yan clip from the captured takes, measure it and write the clip facts.

  python -I tools/dcc/hero/animation/build_clips.py --work <folder with rig.json and mesh.npz> [--only Jog,Sprint] [--sheets] [--facts]

Run dump_rig.py first and export_clips.py after. The captured takes are read from ArtSource/Animation/HuaYan.
"""
from __future__ import annotations

import argparse
import dataclasses
import functools
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np

import bvh
import check
import engine
import loops
import moves
import recipes
from preview import VIEWS, Body, sheet
from retarget import retarget, spread
from rig import Rig, about

ROOT = HERE.parents[3]
SOURCE = ROOT / "ArtSource" / "Animation" / "HuaYan"
STAGE = ROOT / "Staging" / "Characters" / "HuaYan" / "Animations"
FACTS = ROOT / "Content" / "Data" / "HeroAnimation.json"
SPEEDS = {"Walk": (140., 1.9), "Jog": (380., 3.3), "Sprint": (590., 3.75), "StairUpWalk": (59., 2.), "StairDownWalk": (59., 2.),
          "StairUpJog": (177., 3.), "StairDownJog": (177., 3.), "StairUpSprint": (331.9, 3.75), "StairDownSprint": (331.9, 3.75)}
JOINS = {"Jog": 380., "Sprint": 590., "Pivot": 590.}   # speed a start, stop or pivot leaves or reaches


class Studio:
    def __init__(self, work: Path):
        self.rig = Rig(work / "rig.json")
        self.body = Body(work / "mesh.npz", self.rig, .55)
        self.soles = engine.soles(self.rig, self.body.v)
        self.checker = check.Checker(self.rig, self.body, self.soles)

    @functools.lru_cache(None)
    def take(self, name: str):
        motion = bvh.load(SOURCE / f"{name}.bvh")
        stand = bvh.load(SOURCE / f"{recipes.CALIBRATION[name.split('_')[0]]}.bvh")
        along = (motion.position[-1, 0] - motion.position[0, 0]) * [1, 1, 0]
        return retarget(self.rig, motion, stand, along if np.linalg.norm(along) > 100. else None)

    def clips(self) -> dict:
        done = {g.name: loops.build(self.rig, self.soles, g, self.take) for g in recipes.LOOPS}
        moves.everything(moves.Maker(self.rig, self.soles, self.take, done))
        for clip in done.values():  # last, because the clips are made from one another
            at = self.rig.forward(clip.turn, clip.pelvis)
            engine.align_hinges(self.rig, clip.turn, at)
            if clip.name in engine.LONG_KICKS:
                running = done["Sprint"].turn if clip.name == "SprintStart" else None
                if clip.name == "JogStart":
                    jog = done["Jog"].turn
                    running = jog[-7:]  # Only the last tenth of a second follows the loop after the short first step.
                engine.ease_running_ankles(self.rig, clip.turn, at, clip.contacts, loops.FPS, running)
            for side in "lr":
                spread(self.rig, clip.turn, side)
            if clip.loop:
                clip.turn[-1] = clip.turn[0]
        return done


def windows(clip) -> dict:
    """Planted spans of each foot as shares of the clip."""
    seconds = (len(clip.turn) - 1) / loops.FPS
    out = {"l": [], "r": []}
    for c in clip.contacts:
        a, b = max(c.on / seconds, 0.), min(c.off / seconds, 1.)
        if b - a > .01:
            out[c.side].append([round(a, 4), round(b, 4)])
    return {s: sorted(v) for s, v in out.items()}


def floor_of(clip):
    seconds = (len(clip.turn) - 1) / loops.FPS
    def floor(side, start):
        return next(c.at[2] for c in clip.contacts if c.side == side and abs(max(c.on / seconds, 0.) - start) < 2e-3)
    return floor


def measure(studio: Studio, clip, turn, at, hand_step=None) -> dict:
    speed, cadence = SPEEDS.get(clip.name, (0., 0.))
    n = len(turn) - 1
    row = studio.checker.measure(clip.name, turn, at, clip.root, windows(clip), loop=clip.loop, stride=clip.stride, speed=speed,
                                 steps_per_sec=cadence, floor=floor_of(clip), hand_step=hand_step or max(1, n // 40),
                                 rising=bool(clip.stairs) or clip.name in ("JumpRunL", "JumpRunR", "JumpRiseStand", "Fall"))
    made = next((g for g in recipes.LOOPS if g.name == clip.name), None)
    row["source"] = " and ".join([made.take] + ([made.upper[0]] if made.upper else [])) if made else clip.note
    return row


def facts(clips: dict) -> dict:
    rows = []
    for clip in clips.values():
        seconds = (len(clip.turn) - 1) / loops.FPS
        speed = clip.speed or next((v for k, v in JOINS.items() if clip.name.startswith(k)), 0.)
        plan = windows(clip)
        travel = clip.stride if clip.loop else float(abs(clip.root[-1, 0] - clip.root[0, 0]))
        rows.append({"name": clip.name, "asset": f"A_HuaYan_{clip.name}", "loop": clip.loop, "durationSec": round(seconds, 4),
                     "speedCmPerSec": round(speed, 2), "strideCm": round(travel, 2), "left": plan["l"], "right": plan["r"]})
    return {"schemaVersion": 1, "clips": rows}


# Clip, its key, the clip it meets, that clip's phase, and how far the clip has turned her by then.
JOINS_AT = [("JogStopL", 0, "Jog", 0., 0.), ("JogStopR", 0, "Jog", .5, 0.), ("SprintStopL", 0, "Sprint", 0., 0.),
            ("SprintStopR", 0, "Sprint", .5, 0.), ("PivotL", 0, "Sprint", .5, 0.), ("PivotR", 0, "Sprint", 0., 0.),
            ("PivotL", -1, "Sprint", 0., -180.), ("PivotR", -1, "Sprint", .5, 180.), ("JogStart", -2, "Jog", 35 / 36, 0.),
            ("JogStart", -1, "Jog", 0., 0.), ("SprintStart", 33, "Sprint", .25, 0.), ("SprintStart", -1, "Sprint", 0., 0.),
            ("JumpRunL", -1, "Jog", .5, 0.), ("JumpRunR", -1, "Jog", 0., 0.), ("JumpRiseStand", -1, "Fall", 0., 0.)]
JOINS_AT += [("JogStopAirL", 0, "Jog", 2 / 3, 0.), ("JogStopAirR", 0, "Jog", 1 / 6, 0.), ("JogStopAirL", 6, "Jog", 5 / 6, 0.),
             ("JogStopAirR", 6, "Jog", 1 / 3, 0.), ("JogPivotL", 0, "Jog", .75, 0.), ("JogPivotR", 0, "Jog", .25, 0.),
             ("JogPivotL", -1, "Jog", 0., -180.), ("JogPivotR", -1, "Jog", .5, 180.), ("JogStopAirL", -1, "Idle", 0., 0.),
             ("JogStopAirR", -1, "Idle", 0., 0.)]
JOINS_AT += [(k, key, "Idle", 0., yaw) for k, key, yaw in (
    ("JogStopL", -1, 0.), ("JogStopR", -1, 0.), ("SprintStopL", -1, 0.), ("SprintStopR", -1, 0.), ("Land", -1, 0.), ("IdleShift", 0, 0.),
    ("IdleShift", -1, 0.), ("JogStart", 0, 0.), ("SprintStart", 0, 0.), ("TurnL90", -1, 90.), ("TurnR90", -1, -90.),
    ("TurnL180", -1, 180.), ("TurnR180", -1, -180.), ("TurnL90", 0, 0.), ("TurnR90", 0, 0.), ("TurnL180", 0, 0.), ("TurnR180", 0, 0.))]


def joins(studio: Studio, clips: dict) -> list[dict]:
    """Largest joint gap where one clip hands over to another. Blending has to hide whatever is left."""
    rows = []
    keep = [i for i, k in enumerate(studio.rig.names) if not k.startswith("ik_")]
    place = {k: studio.rig.forward(c.turn, c.pelvis)[:, keep] for k, c in clips.items()}
    for name, key, other, phase, yaw in JOINS_AT:
        there = place[other][int(round(phase * (len(place[other]) - 1)))] @ about((0., 0., 1.), yaw).T
        gap = np.linalg.norm(place[name][key] - there, axis=1)
        rows.append({"clip": name, "key": key, "meets": other, "phase": phase, "gap_cm": round(float(gap.max()), 2),
                     "joint": studio.rig.names[keep[int(gap.argmax())]]})
    return rows


def quaternion(r: np.ndarray) -> np.ndarray:
    """Rotation matrices to x, y, z, w. Exact at every angle: near a half turn a rotation vector loses its axis."""
    m = np.asarray(r, float)
    x, y, z = m[..., 0, 0], m[..., 1, 1], m[..., 2, 2]
    # Four times q times its own transpose. The row with the largest diagonal is the safest one to divide by.
    outer = np.empty((*m.shape[:-2], 4, 4))
    outer[..., 0, 0], outer[..., 1, 1] = 1. + x - y - z, 1. - x + y - z
    outer[..., 2, 2], outer[..., 3, 3] = 1. - x - y + z, 1. + x + y + z
    for i, j, value in ((0, 1, m[..., 1, 0] + m[..., 0, 1]), (0, 2, m[..., 0, 2] + m[..., 2, 0]), (1, 2, m[..., 2, 1] + m[..., 1, 2]),
                        (0, 3, m[..., 2, 1] - m[..., 1, 2]), (1, 3, m[..., 0, 2] - m[..., 2, 0]), (2, 3, m[..., 1, 0] - m[..., 0, 1])):
        outer[..., i, j] = outer[..., j, i] = value
    best = np.argmax(np.diagonal(outer, axis1=-2, axis2=-1), -1)
    q = np.take_along_axis(outer, best[..., None, None], -2)[..., 0, :]
    return q / np.linalg.norm(q, axis=-1, keepdims=True)


def joint_samples(studio: Studio, clips: dict, folder: Path) -> dict:
    """Every joint read back from each FBX at evenly spread keys, in Unreal axes, for the import check."""
    names = studio.rig.names
    flip = np.diag([1., -1., 1.])
    out = {}
    for clip in clips.values():
        data = np.load(folder / f"{clip.name}.npz")
        frames = np.unique(np.linspace(0, len(data["at"]) - 1, min(len(data["at"]), 9)).round().astype(int))
        values = np.concatenate([data["at"][frames] @ flip, quaternion(flip @ data["turn"][frames] @ flip)], -1)
        out[clip.name] = {str(f): {k: [round(float(v), 6) for v in p] for k, p in zip(names, row)} for f, row in zip(frames, values)}
    return {"space": "Component space, +X forward, +Y right, +Z up, 60 keys per second. Position in centimetres, then the turn away "
                     "from the rest pose as a quaternion x, y, z, w.", "clips": out}


def treads(clip, frame):
    c, tread, rise, root = clip.contacts[0], clip.stairs["tread"], clip.stairs["rise"], clip.root[frame]
    return [(c.at[0] + (i - .5) * tread - root[0], c.at[0] + (i + .5) * tread - root[0], c.at[2] + i * rise - root[2])
            for i in range(-25, 26)]


def draw(studio: Studio, clip, turn, at, path: Path, count=12, views=("side", "front", "rear")) -> None:
    n = len(turn) - 1
    frames = np.linspace(0, n, count + 1).round().astype(int)[:-1] if clip.loop else np.linspace(0, n, count).round().astype(int)
    skins = [studio.body.pose(turn[f], at[f]) for f in frames]
    planted = windows(clip)
    def label(f):
        feet = "".join(s.upper() for s in "lr" if any(a - 1e-4 <= f / n <= b + 1e-4 for a, b in planted[s]))
        return f"{clip.name} {f} {f / 60:.2f}s {feet}"
    rows = [[studio.body.draw(v, VIEWS[w], 1.45, (190, 290), base=54 if clip.stairs else 24,
                              ground=treads(clip, f) if clip.stairs and w == "side" else None) for v, f in zip(skins, frames)] for w in views]
    sheet(rows, [[label(f) for f in frames] for _ in views], path)


_studio = None


def _start(work):
    global _studio
    _studio = Studio(Path(work))


def _job(clip, sheets, transforms, hand_step):
    if transforms:
        data = np.load(transforms)
        turn, at = data["turn"], data["at"]
    else:
        turn, at = clip.turn, _studio.rig.forward(clip.turn, clip.pelvis)
    if len(turn) != len(clip.turn):
        raise ValueError(f"{clip.name} has {len(turn)} frames and should have {len(clip.turn)}")
    row = measure(_studio, clip, turn, at, hand_step)
    if transforms:
        away = _studio.rig.forward(clip.turn, clip.pelvis)
        keep = [i for i, k in enumerate(_studio.rig.names) if not k.startswith("ik_")]
        row["export_error_cm"] = round(float(np.linalg.norm(at - away, axis=2)[:, keep].max()), 5)
        if row["export_error_cm"] > .02:
            row["faults"].append("export_error")
    if sheets:
        draw(_studio, clip, turn, at, Path(sheets) / f"{clip.name}.png")
    return row


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--sheets", action="store_true")
    ap.add_argument("--facts", action="store_true", help="write HeroAnimation.json")
    ap.add_argument("--exported", action="store_true", help="measure the transforms read back from the exported FBX files")
    ap.add_argument("--fast", action="store_true", help="sample hands less often")
    args = ap.parse_args()
    studio = Studio(args.work)
    clips = studio.clips()
    poses = args.work / "poses"
    poses.mkdir(parents=True, exist_ok=True)
    for name, clip in clips.items():
        if not args.exported:
            np.savez(poses / f"{name}.npz", turn=clip.turn, at=studio.rig.forward(clip.turn, clip.pelvis), root=clip.root)
    wanted = [c for c in clips.values() if not args.only or any(c.name.startswith(k) for k in args.only.split(","))]
    folder = str(args.work / "sheets") if args.sheets else None
    with ProcessPoolExecutor(min(4, len(wanted)), initializer=_start, initargs=(str(args.work),)) as pool:
        jobs = [pool.submit(_job, dataclasses.replace(c, carry=None), folder, str(args.work / "exported" / f"{c.name}.npz") if args.exported else None,
                            max(1, len(c.turn) // 12) if args.fast else None) for c in wanted]
        rows = [j.result() for j in jobs]
    met = joins(studio, clips)
    print("JOINS", "  ".join(f"{k['clip']}[{k['key']}]={k['gap_cm']} {k['joint']}" for k in met if k["gap_cm"] > 1.))
    bad = 0
    for row in rows:
        bad += bool(row["faults"])
        print(f"{row['clip']:16s} {row['frames'] - 1:4d}f drift {row['drift_l_cm']:.2f}/{row['drift_r_cm']:.2f} "
              f"knee {row['knee_l_deg'][0]:.0f}-{row['knee_l_deg'][1]:.0f}/{row['knee_r_deg'][0]:.0f}-{row['knee_r_deg'][1]:.0f} "
              f"snap {row['knee_l_snap_deg']:.0f}/{row['knee_r_snap_deg']:.0f} hand {row['hand_clear_cm']['l'][0]:.1f}/{row['hand_clear_cm']['r'][0]:.1f} forearm {row['forearm_clear_cm']['l'][0]:.1f}/{row['forearm_clear_cm']['r'][0]:.1f} armlet {row['armlet_clear_cm']['l'][0]:.1f}/{row['armlet_clear_cm']['r'][0]:.1f} hair {row['hair_clear_cm']['l'][0]:.1f}/{row['hair_clear_cm']['r'][0]:.1f} "
              f"low {row['swing_low_l_cm']:.1f}/{row['swing_low_r_cm']:.1f} hips {row['pelvis_height_cm'][0]:.0f}-{row['pelvis_height_cm'][1]:.0f} lean {row['trunk_lean_deg']:.0f} "
              f"{'FAULTS ' + ','.join(row['faults']) if row['faults'] else 'ok'}")
    if args.exported and not args.only:
        STAGE.mkdir(parents=True, exist_ok=True)
        report = {"measured": "joint transforms read back from the exported FBX files", "limits": check.LIMITS, "joins": met, "clips": rows}
        (STAGE / "joints.json").write_text(json.dumps(joint_samples(studio, clips, args.work / "exported"), separators=(",", ":")) + "\n",
                                           encoding="utf8", newline="\n")
        (STAGE / "report.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf8", newline="\n")
    if args.facts:
        text = json.dumps(facts(clips), indent=2) + "\n"
        text = re.sub(r"\[\s+([\d.]+),\s+([\d.]+)\s+\]", r"[\1, \2]", text)
        if len(text.encode()) >= 64 * 1024:
            raise ValueError("Clip facts are larger than 64 KiB")
        FACTS.write_text(text, encoding="utf8", newline="\n")
    print("CLIPS", len(rows), "with faults", bad)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
