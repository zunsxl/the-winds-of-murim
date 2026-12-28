"""Move a captured performance onto Hua Yan by limb direction.

Both figures are first put in the same stand: her limbs are turned until they point the way the performer's limbs point
in their calibration take. Every joint then receives the performer's rotation away from that stand. Limb directions
therefore match exactly while her bone lengths, palms and soles stay her own.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np

import bvh
from rig import Rig, about, between, blend, unit

# Her joint, the captured joint it follows, and the captured segment used to line up the stand.
ARMS = (("clavicle", "Shoulder", None), ("upperarm", "Arm", "ForeArm"), ("lowerarm", "ForeArm", "Hand"), ("hand", "Hand", None))
LEGS = (("thigh", "UpLeg", "Leg"), ("calf", "Leg", "Foot"))
NEXT = {"upperarm": "lowerarm", "lowerarm": "hand", "thigh": "calf", "calf": "foot"}
SPINE = {"spine_01": .18, "spine_02": .36, "spine_03": .55, "spine_04": .75, "spine_05": 1.}
NAMES = {"l": "Left", "r": "Right"}


@dataclass
class Take:
    """A performance on her skeleton, sampled at the captured rate, travelling along +X from the origin."""
    fps: float
    turn: np.ndarray            # frames x 89 x 3 x 3
    pelvis: np.ndarray          # frames x 3, scaled to her hips
    ankle: dict = field(default_factory=dict)   # side to frames x 3, scaled like the pelvis
    pitch: dict = field(default_factory=dict)   # side to foot pitch in degrees, positive with the heel up
    ball: dict = field(default_factory=dict)    # side to toe joint position
    scale: float = 1.
    stand: dict = field(default_factory=dict)   # leg joint to the turn that gave her the performer's own stand


def level(v: np.ndarray) -> np.ndarray:
    return unit(v * np.array([1., 1., 0.]))


def facing(m: bvh.Motion) -> np.ndarray:
    """Horizontal heading of the hips per frame."""
    across = level(m.at("LeftUpLeg") - m.at("RightUpLeg"))
    return np.cross(across, np.array([0., 0., 1.]))


def yaw_to_x(direction: np.ndarray) -> np.ndarray:
    return about((0., 0., 1.), -np.degrees(np.arctan2(direction[..., 1], direction[..., 0])))


def stand(rig: Rig, cal: bvh.Motion) -> tuple[dict, dict]:
    """Average captured joint rotations in the stand, and the turns that put her in it."""
    mid = slice(len(cal.position) // 4, max(len(cal.position) * 3 // 4, len(cal.position) // 4 + 1))
    to_x = yaw_to_x(facing(cal)[mid].mean(0))
    frame = cal.position[mid].mean(0) @ to_x.T
    middle = (mid.start + mid.stop) // 2
    base = {n: to_x @ cal.rotation[middle, i] for i, n in enumerate(cal.names)}
    matched = {}
    for side, name in NAMES.items():
        for mine, theirs, tip in (*ARMS, *LEGS):
            if tip:
                way = frame[cal.index(name + tip)] - frame[cal.index(name + theirs)]
                matched[f"{mine}_{side}"] = between(rig.offset(f"{mine}_{side}", f"{NEXT[mine]}_{side}"), way)
        matched[f"hand_{side}"] = matched[f"lowerarm_{side}"]
        toe = level(frame[cal.index(name + "ToeBase")] - frame[cal.index(name + "Foot")])
        mine = level(rig.offset(f"foot_{side}", f"ball_{side}"))
        matched[f"foot_{side}"] = between(mine, toe)
    return base, matched


def spread(rig: Rig, turn: np.ndarray, side: str) -> None:
    """Share roll along each limb with the twist joints, so skin near a shoulder, hip, wrist or ankle does not wring."""
    def roll(child: str, parent: str, along: np.ndarray, reference: np.ndarray) -> np.ndarray:
        """Turn of `child` about its own bone beyond what `parent` with the same direction would have."""
        c = turn[:, rig.index[child]]
        p = turn[:, rig.index[parent]] @ reference
        swing = between((p @ along[..., None])[..., 0], (c @ along[..., None])[..., 0]) @ p
        rest = np.swapaxes(swing, -1, -2) @ c
        probe = unit(np.cross(along, np.array([.3, .8, .52])))
        moved = (rest @ probe[..., None])[..., 0]
        return np.degrees(np.arctan2((np.cross(probe, moved) * along).sum(-1), (probe * moved).sum(-1)))

    for bone, parent, tip in (("upperarm", f"clavicle_{side}", "lowerarm"), ("thigh", "pelvis", "calf")):
        along = unit(rig.offset(f"{bone}_{side}", f"{tip}_{side}"))
        # Compare against a relaxed hanging limb. Straight from the bind A-pose would count the drop itself as roll.
        angle = np.clip(roll(f"{bone}_{side}", parent, along, np.eye(3)), -100., 100.)
        for name, share in ((f"{bone}_twist_01_{side}", .75), (f"{bone}_twist_02_{side}", .35)):
            turn[:, rig.index[name]] = turn[:, rig.index[f"{bone}_{side}"]] @ about(along, -angle * share)
    for bone, tip in (("lowerarm", "hand"), ("calf", "foot")):
        along = unit(rig.offset(f"{bone}_{side}", f"{tip}_{side}"))
        angle = np.clip(roll(f"{tip}_{side}", f"{bone}_{side}", along, np.eye(3)), -100., 100.)
        for name, share in ((f"{bone}_twist_01_{side}", .7), (f"{bone}_twist_02_{side}", .35)):
            turn[:, rig.index[name]] = turn[:, rig.index[f"{bone}_{side}"]] @ about(along, angle * share)


def retarget(rig: Rig, source: bvh.Motion, cal: bvh.Motion, along=None) -> Take:
    """Put a take on her skeleton. `along` is the travel direction in capture space, or None for the hips' heading."""
    base, matched = stand(rig, cal)
    if along is None:
        along = facing(source).mean(0)
    to_x = yaw_to_x(np.asarray(along, float))
    n = len(source.position)
    turn = np.broadcast_to(np.eye(3), (n, len(rig.names), 3, 3)).copy()

    def delta(name: str) -> np.ndarray:
        return to_x @ source.rotation[:, source.index(name)] @ base[name].T

    hips, chest, neck, head = (delta(k) for k in ("Hips", "Spine1", "Neck", "Head"))
    turn[:, rig.index["pelvis"]] = hips
    for bone, share in SPINE.items():
        turn[:, rig.index[bone]] = blend(hips, chest, np.full(n, share))
    turn[:, rig.index["neck_01"]] = blend(chest, neck, np.full(n, .6))
    turn[:, rig.index["neck_02"]] = blend(neck, head, np.full(n, .5))
    turn[:, rig.index["head"]] = head
    for side, name in NAMES.items():
        for mine, theirs, _ in (*ARMS, *LEGS):
            turn[:, rig.index[f"{mine}_{side}"]] = delta(name + theirs) @ matched.get(f"{mine}_{side}", np.eye(3))
        turn[:, rig.index[f"foot_{side}"]] = delta(name + "Foot") @ matched[f"foot_{side}"]
        turn[:, rig.index[f"ball_{side}"]] = turn[:, rig.index[f"foot_{side}"]]
        rig.follow(turn, *(c for c in rig.names if c.endswith("metacarpal_" + side) or c == "thumb_01_" + side))
        spread(rig, turn, side)

    # One scale for everything that touches the ground: hip joint height in the stand.
    hip = .5 * (cal.at("LeftUpLeg") + cal.at("RightUpLeg"))[:, 2].mean()
    floor = min(np.percentile(cal.at(k + "ToeBase")[:, 2], 20) for k in NAMES.values())
    ball = .5 * (rig.head[rig.index["ball_l"], 2] + rig.head[rig.index["ball_r"], 2])
    scale = (rig.head[rig.index["thigh_l"], 2] - ball) / (hip - floor)
    place = lambda p: ((p - source.position[0, 0] * [1, 1, 0]) @ to_x.T - [0, 0, floor]) * scale + [0, 0, ball]
    middle = .5 * (rig.head[rig.index["thigh_l"]] + rig.head[rig.index["thigh_r"]]) - rig.head[rig.index["pelvis"]]
    hips_mid = place(.5 * (source.at("LeftUpLeg") + source.at("RightUpLeg")))
    take = Take(source.fps, turn, hips_mid - np.einsum("fij,j->fi", hips, middle), scale=scale,
                stand={k: v for k, v in matched.items() if k.startswith(("thigh", "calf"))})
    for side, name in NAMES.items():
        take.ankle[side] = place(source.at(name + "Foot"))
        take.ball[side] = place(source.at(name + "ToeBase"))
        flat = level(rig.offset(f"foot_{side}", f"ball_{side}"))
        tip = np.einsum("fij,j->fi", turn[:, rig.index[f"foot_{side}"]], flat)
        take.pitch[side] = -np.degrees(np.arcsin(np.clip(tip[:, 2], -1, 1)))
    return take


def straight_legs(rig: Rig, take: Take) -> Take:
    """The take with its legs measured from her own straight stand. The captured joint centres leave every performer 8 to 13
    degrees of knee bend when he stands upright, and that bend would otherwise be added to every pose."""
    turn = take.turn.copy()
    for bone, r in take.stand.items():
        turn[:, rig.index[bone]] = turn[:, rig.index[bone]] @ r.T
    return replace(take, turn=turn)


def lean(rig: Rig, turn: np.ndarray) -> np.ndarray:
    """Forward tilt of the trunk in degrees, hips to the base of the neck."""
    pelvis = np.zeros((len(turn), 3))
    at = rig.forward(turn, pelvis)
    up = at[:, rig.index["neck_01"]] - at[:, rig.index["pelvis"]]
    return np.degrees(np.arctan2(up[:, 0], up[:, 2]))
