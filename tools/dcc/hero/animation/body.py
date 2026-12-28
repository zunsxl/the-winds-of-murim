"""Shared adjustments to a retargeted body: trunk lean, level head, relaxed hands and arms clear of the hips."""
from __future__ import annotations

import math

import numpy as np

from rig import Rig, about, blend, exp, log, unit

SPINE = ("spine_01", "spine_02", "spine_03", "spine_04", "spine_05")
FINGERS = ("index", "middle", "ring", "pinky")
# Degrees of curl at the three joints of index, middle, ring and little finger, then the thumb.
RELAXED = {"l": ((13, 17, 9), (17, 21, 11), (21, 25, 13), (24, 27, 14), (4, 9, 7)),
           "r": ((9, 14, 8), (15, 22, 12), (20, 27, 15), (26, 30, 16), (6, 12, 6))}


def tree(rig: Rig, top: str) -> list[int]:
    """A joint and everything below it."""
    chosen = {rig.index[top]}
    for j, p in enumerate(rig.parents):
        if p in chosen:
            chosen.add(j)
    return sorted(chosen)


def rotate(rig: Rig, turn: np.ndarray, top: str, r: np.ndarray) -> None:
    """Rotate a joint and its whole branch in character space."""
    j = tree(rig, top)
    turn[:, j] = (r[:, None] if r.ndim == 3 else r) @ turn[:, j]


def tilt(rig: Rig, turn: np.ndarray, hips, chest, head=0., axis=(0., 1., 0.)) -> None:
    """Pitch the hips and trunk by these many degrees in all, then turn the head back by `head`."""
    n = len(turn)
    hips, chest, head = (np.broadcast_to(np.asarray(k, float), (n,)) for k in (hips, chest, head))
    legs = [j for s in "lr" for j in tree(rig, f"thigh_{s}")]
    keep = turn[:, legs].copy()
    rotate(rig, turn, "pelvis", about(axis, hips))
    turn[:, legs] = keep
    for k, bone in enumerate(SPINE):
        rotate(rig, turn, bone, about(axis, (chest - hips) / len(SPINE)))
    for bone, share in (("neck_01", .3), ("neck_02", .3), ("head", .4)):
        rotate(rig, turn, bone, about(axis, -head * share))


def side_lean(rig: Rig, turn: np.ndarray) -> np.ndarray:
    """How far the ribs tip to her right, in degrees."""
    return np.degrees(np.arcsin(np.clip(turn[:, rig.index["spine_05"], 2, 1], -1., 1.)))


def calm_trunk(rig: Rig, turn: np.ndarray, frames: int = 3) -> None:
    """Average spine, neck and head over some captured frames either way. One misread frame there jerks everything above it."""
    weights = np.array([math.comb(2 * frames, k) for k in range(2 * frames + 1)]) / 4. ** frames
    local = {}
    for bone in (*SPINE, "neck_01", "neck_02", "head"):
        j = rig.index[bone]
        own = np.swapaxes(turn[:, rig.parents[j]], -1, -2) @ turn[:, j]
        near = [log(np.swapaxes(own, -1, -2) @ own[np.clip(np.arange(len(own)) + k - frames, 0, len(own) - 1)]) for k in range(2 * frames + 1)]
        local[bone] = own @ exp(sum(w * v for w, v in zip(weights, near)))
    for bone, own in local.items():
        j = rig.index[bone]
        rotate(rig, turn, bone, turn[:, rig.parents[j]] @ own @ np.swapaxes(turn[:, j], -1, -2))


def steady_head(rig: Rig, turn: np.ndarray, target: np.ndarray, keep: float) -> None:
    """Hold the face towards `target` (a turn), keeping this share of its captured movement."""
    j = rig.index["head"]
    want = blend(np.broadcast_to(target, turn[:, j].shape), turn[:, j], np.full(len(turn), keep))
    fix = log(want @ np.swapaxes(turn[:, j], -1, -2))
    for bone, share in (("neck_01", .25), ("neck_02", .35), ("head", 1.)):
        rest = 1. if bone == "head" else share
        if bone == "head":
            rotate(rig, turn, bone, want @ np.swapaxes(turn[:, j], -1, -2))
        else:
            rotate(rig, turn, bone, exp(fix * rest))


def arms(rig: Rig, turn: np.ndarray, out: dict, elbow: float = 9., bend: dict | None = None,
         front: float = 0.) -> None:
    """Swing each upper arm away from the body by `out` degrees, carry it `front` degrees forward and keep at least
    `elbow` degrees of flexion."""
    for side, sign in (("l", 1.), ("r", -1.)):
        amount = np.broadcast_to(np.asarray(out[side], float), (len(turn),))
        chest = turn[:, rig.index["spine_05"]] @ np.array([1., 0., 0.])
        fore = unit(chest * [1., 1., 0.])
        rotate(rig, turn, f"upperarm_{side}", about(fore, sign * amount))
        if front:
            rotate(rig, turn, f"upperarm_{side}", about(np.cross(fore, [0., 0., 1.]), np.full(len(turn), front)))
        upper = np.einsum("fij,j->fi", turn[:, rig.index[f"upperarm_{side}"]], rig.offset(f"upperarm_{side}", f"lowerarm_{side}"))
        lower = np.einsum("fij,j->fi", turn[:, rig.index[f"lowerarm_{side}"]], rig.offset(f"lowerarm_{side}", f"hand_{side}"))
        # The forearm folds forward about the axis across the arm.
        # A clearly bent elbow already shows that axis. Use it, because an arm swung forward hides the other one.
        fold = np.cross(unit(upper), unit(lower))
        trust = np.clip((np.linalg.norm(fold, axis=1, keepdims=True) - .15) / .35, 0., 1.)
        hinge = unit((1. - trust) * unit(np.cross(upper, fore)) + trust * unit(fold))
        now = np.degrees(np.arctan2((np.cross(upper, lower) * hinge).sum(1), (upper * lower).sum(1)))
        want = elbow + 6. * np.logaddexp(0., (now - elbow) / 6.) if elbow else now
        want = want + (np.broadcast_to(np.asarray(bend[side], float), now.shape) if bend else 0.)
        rotate(rig, turn, f"lowerarm_{side}", about(hinge, want - now))


def hands(rig: Rig, turn: np.ndarray, curls: dict, wrist: dict | None = None) -> None:
    """Carry each hand on its forearm and close the fingers by the given amounts. Metacarpals stay flat."""
    for side in "lr":
        for finger, angles in zip((*FINGERS, "thumb"), curls[side]):
            for k, angle in enumerate(angles, 1):
                j = rig.index[f"{finger}_0{k}_{side}"]
                parent = turn[:, rig.parents[j]]
                turn[:, j] = parent @ about(rig.rest[j][:, 2], angle)


def soften_wrists(rig: Rig, turn: np.ndarray, keep: float, limit: float = 28.) -> None:
    """Keep a share of the captured wrist motion and round off anything past a comfortable angle."""
    for side in "lr":
        fore, hand = turn[:, rig.index[f"lowerarm_{side}"]], turn[:, rig.index[f"hand_{side}"]].copy()
        v = log(np.swapaxes(fore, -1, -2) @ hand) * keep
        a = np.degrees(np.linalg.norm(v, axis=1))
        v *= np.where(a > 1e-6, limit * np.tanh(a / limit) / np.maximum(a, 1e-6), 1.)[:, None]
        rotate(rig, turn, f"hand_{side}", fore @ exp(v) @ np.swapaxes(hand, -1, -2))
